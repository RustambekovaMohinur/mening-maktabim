"""Comprehensive end-to-end integration test suite for Mening Maktabim backend.

Exercises every role, permission guard, and domain feature against a real async DB.
"""

from __future__ import annotations

import os
import tempfile
from datetime import date, datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Configure isolated async SQLite database for automated CI/local smoke testing
_TMP_DB = os.path.join(tempfile.gettempdir(), "mening_maktabim_test.db")
if os.path.exists(_TMP_DB):
    os.remove(_TMP_DB)

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP_DB}"
os.environ["SECRET_KEY"] = "test-super-secret-key-for-mening-maktabim-verification-64chars!"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["AI_ALLOW_DETERMINISTIC_FALLBACK"] = "true"
os.environ["RATE_LIMIT_DEFAULT"] = "1000/minute"

from app.main import app  # noqa: E402
from seed import seed_database  # noqa: E402


@pytest_asyncio.fixture(scope="module")
async def seeded_client():
    await seed_database()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


async def _login(client: AsyncClient, email: str, password: str) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_full_mening_maktabim_lifecycle(seeded_client: AsyncClient):
    client = seeded_client

    # 1. Health & security headers
    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["database"] == "connected"
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"

    # 2. Auth login for all 4 roles + refresh rotation + /me
    dir_auth = await _login(client, "director@maktab51.uz", "Director123!")
    tchr_auth = await _login(client, "matematika@maktab51.uz", "Teacher123!")
    stu_auth = await _login(client, "jasur@maktab51.uz", "Student123!")
    par_auth = await _login(client, "otaona.jasur@maktab51.uz", "Parent123!")

    dir_hdr = _auth_header(dir_auth["access_token"])
    tchr_hdr = _auth_header(tchr_auth["access_token"])
    stu_hdr = _auth_header(stu_auth["access_token"])
    par_hdr = _auth_header(par_auth["access_token"])

    me_stu = await client.get("/api/v1/auth/me", headers=stu_hdr)
    assert me_stu.status_code == 200
    assert me_stu.json()["role"] == "student"
    assert len(me_stu.json()["enrolled_class_ids"]) >= 1
    jasur_id = me_stu.json()["id"]
    class_9a_id = me_stu.json()["enrolled_class_ids"][0]

    # Token refresh rotation (old refresh token becomes invalid)
    ref_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": stu_auth["refresh_token"]},
    )
    assert ref_resp.status_code == 200
    replay_ref = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": stu_auth["refresh_token"]},
    )
    assert replay_ref.status_code == 401

    # 3. Timetable & Mystery Grade ('Sirli baho') masking + reveal
    tt = await client.get("/api/v1/timetable", headers=stu_hdr)
    assert tt.status_code == 200
    assert len(tt.json()) >= 5

    grades_before = await client.get("/api/v1/grades", headers=stu_hdr)
    assert grades_before.status_code == 200
    mystery_grades = [g for g in grades_before.json() if g["is_mystery"] and not g["is_revealed"]]
    assert len(mystery_grades) == 1
    assert mystery_grades[0]["score"] is None  # Strictly hidden before reveal!

    reveal_resp = await client.post(
        f"/api/v1/gamification/grades/{mystery_grades[0]['id']}/reveal",
        headers=stu_hdr,
    )
    assert reveal_resp.status_code == 200
    assert reveal_resp.json()["is_revealed"] is True
    assert reveal_resp.json()["score"] == 5.0
    assert reveal_resp.json()["revealed_at"] is not None

    # 4. Gamification: Award, Penalty (Jarima), Star Shop Grade Boost, Weekly Bronze Leaderboard
    award_resp = await client.post(
        "/api/v1/gamification/stars/award",
        headers=tchr_hdr,
        json={"student_id": jasur_id, "amount": 10, "reason": "Faol ishtirok uchun"},
    )
    assert award_resp.status_code == 201

    pen_resp = await client.post(
        "/api/v1/gamification/stars/penalty",
        headers=tchr_hdr,
        json={"student_id": jasur_id, "amount": 3, "reason": "Daftar olib kelmagan"},
    )
    assert pen_resp.status_code == 201
    assert pen_resp.json()["amount"] == -3

    # Buy grade boost for Jasur's 4.0 grade
    boostable = [
        g for g in grades_before.json() if g["score"] == 4.0 and not g["boosted_by_stars"]
    ][0]
    shop_resp = await client.post(
        "/api/v1/gamification/shop/buy-grade",
        headers=stu_hdr,
        json={"grade_id": boostable["id"]},
    )
    assert shop_resp.status_code == 201
    assert shop_resp.json()["previous_score"] == 4.0
    assert shop_resp.json()["new_score"] == 5.0

    lb_resp = await client.get(f"/api/v1/gamification/leaderboard/{class_9a_id}", headers=stu_hdr)
    assert lb_resp.status_code == 200
    assert lb_resp.json()["bronze_winner_id"] is not None
    assert lb_resp.json()["entries"][0]["bronze_status"] is True

    # 5. Teacher Leave Approval -> Notification Cascade
    leaves_resp = await client.get("/api/v1/teacher-leaves", headers=dir_hdr)
    assert leaves_resp.status_code == 200
    pending_leave = [lv for lv in leaves_resp.json() if lv["status"] == "pending"][0]
    review_resp = await client.patch(
        f"/api/v1/teacher-leaves/{pending_leave['id']}/review",
        headers=dir_hdr,
        json={"status": "approved", "review_note": "Tasdiqlandi, o'rinbosar tayinlandi."},
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["status"] == "approved"
    assert review_resp.json()["notified_users_count"] >= 2

    # 6. AI Pedagogy: Notes-to-Test -> 10 MCQs -> Anti-Cheat Violation Limit -> Lock & Teacher Alert
    subjects = (await client.get("/api/v1/subjects", headers=stu_hdr)).json()
    math_subj_id = subjects[0]["id"]
    notes_resp = await client.post(
        "/api/v1/ai/notes-to-test",
        headers=stu_hdr,
        json={
            "subject_id": math_subj_id,
            "title": "Pifagor teoremasi konspekti",
            "note_text": (
                "To'g'ri burchakli uchburchakda gipotenuzaning kvadrati katetlar kvadratlari yig'indisiga teng: "
                "c^2 = a^2 + b^2. Gipotenuzaga qarshi yotgan burchak 90 gradusga teng. "
                "Misr uchburchagining tomonlari 3, 4 va 5 ga teng bo'ladi. "
                "Bu teorema geometriya va arxitekturada masofalarni hisoblashda keng qo'llaniladi."
            ),
            "max_violations": 2,
        },
    )
    assert notes_resp.status_code == 201
    exam_data = notes_resp.json()
    assert len(exam_data["questions"]) == 10
    exam_id = exam_data["id"]

    # Record 2 anti-cheat violations -> exam must terminate & alert teacher
    v1 = await client.post(
        f"/api/v1/exams/{exam_id}/violation",
        headers=stu_hdr,
        json={"violation_type": "tab_switch", "details": "Boshqa oynaga o'tdi"},
    )
    assert v1.status_code == 200
    assert v1.json()["exam_terminated"] is False

    v2 = await client.post(
        f"/api/v1/exams/{exam_id}/violation",
        headers=stu_hdr,
        json={"violation_type": "copy_attempt", "details": "Matn nusxalashga urindi"},
    )
    assert v2.status_code == 200
    assert v2.json()["exam_terminated"] is True
    assert v2.json()["attempt_status"] == "terminated_anticheat"
    assert v2.json()["teacher_notified"] is True

    # Submitting a terminated exam must be rejected (403)
    blocked_submit = await client.post(
        f"/api/v1/exams/{exam_id}/submit",
        headers=stu_hdr,
        json={"answers": {str(exam_data["questions"][0]["id"]): 0}},
    )
    assert blocked_submit.status_code == 403

    # Also test a clean exam submission
    notes_resp_2 = await client.post(
        "/api/v1/ai/notes-to-test",
        headers=stu_hdr,
        json={
            "subject_id": math_subj_id,
            "title": "Funksiyalar konspekti",
            "note_text": (
                "Chiziqli funksiya y = kx + b ko'rinishida beriladi. "
                "Bu yerda k burchak koeffitsiyenti, b esa ordinata o'qi bilan kesishish nuqtasi. "
                "Agar k > 0 bo'lsa funksiya o'suvchi, k < 0 bo'lsa kamayuvchi bo'ladi."
            ),
        },
    )
    assert notes_resp_2.status_code == 201
    exam2 = notes_resp_2.json()
    submit_ok = await client.post(
        f"/api/v1/exams/{exam2['id']}/submit",
        headers=stu_hdr,
        json={"answers": {str(q["id"]): 0 for q in exam2["questions"]}},
    )
    assert submit_ok.status_code == 200
    assert submit_ok.json()["status"] == "submitted"
    assert submit_ok.json()["total_questions"] == 10

    # 7. Online Spravka + AI Tutor (Parent submits for Jasur, Jasur completes 5-question quiz)
    spr_resp = await client.post(
        "/api/v1/ai/online-spravka",
        headers=par_hdr,
        json={
            "student_id": jasur_id,
            "subject_id": math_subj_id,
            "absence_date": (date.today() + timedelta(days=3)).isoformat(),
            "reason": "Stomatolog ko'rigiga borish zarurati",
            "document_reference": "DENT-2026-441",
            "missed_topic_override": "Chiziqli tengsizliklar tizimi",
        },
    )
    assert spr_resp.status_code == 201
    spr_data = spr_resp.json()
    assert len(spr_data["catchup_quiz"]["questions"]) == 5

    quiz_complete = await client.post(
        f"/api/v1/ai/online-spravka/{spr_data['id']}/complete-quiz",
        headers=stu_hdr,
        json={"answers": [0, 1, 2, 3, 0]},
    )
    assert quiz_complete.status_code == 200
    assert quiz_complete.json()["is_completed"] is True

    # 8. Safety: GPS Check-in (inside & outside geofence), Free-Time Radar, SOS
    checkin_in = await client.post(
        "/api/v1/safety/check-in",
        headers=stu_hdr,
        json={"latitude": 41.311100, "longitude": 69.240580, "accuracy_meters": 6.0},
    )
    assert checkin_in.status_code == 201
    assert checkin_in.json()["status"] == "present"
    assert checkin_in.json()["distance_meters"] < 150.0
    assert checkin_in.json()["parents_notified_count"] == 1

    checkin_out = await client.post(
        "/api/v1/safety/check-in",
        headers=stu_hdr,
        json={"latitude": 41.325000, "longitude": 69.260000, "accuracy_meters": 10.0},
    )
    assert checkin_out.status_code == 201
    assert checkin_out.json()["status"] == "outside_geofence"
    assert checkin_out.json()["distance_meters"] > 150.0

    radar = await client.get(
        f"/api/v1/safety/radar/{jasur_id}",
        headers=par_hdr,
        params={"at_timestamp": datetime(2026, 12, 1, 9, 0, tzinfo=timezone(timedelta(hours=5))).isoformat()},
    )
    assert radar.status_code == 200
    assert radar.json()["schedule_state"] == "in_lesson"

    sos_resp = await client.post(
        "/api/v1/safety/sos",
        headers=stu_hdr,
        json={"latitude": 41.3112, "longitude": 69.2406, "message": "Yordam kerak!"},
    )
    assert sos_resp.status_code == 201
    assert sos_resp.json()["notified_recipients_count"] >= 3  # parent + homeroom teacher + director

    # 9. Secret Report ('Maxfiy Ariza') — strictly director-only visibility
    sec_submit = await client.post(
        "/api/v1/management/secret-reports",
        headers=stu_hdr,
        json={
            "category": "safety",
            "subject_title": "Maktab hovlisidagi yo'lak xavfsizligi",
            "content": "Yomg'ir yog'ganda kirish zinapoyasi juda sirpanchiq bo'lib qolmoqda.",
        },
    )
    assert sec_submit.status_code == 201
    assert sec_submit.json()["masked_sender_ref"].startswith("MAXFIY-")

    # Teacher, student, parent MUST get 403 on GET /secret-reports
    for forbidden_hdr in (tchr_hdr, stu_hdr, par_hdr):
        forb = await client.get("/api/v1/management/secret-reports", headers=forbidden_hdr)
        assert forb.status_code == 403

    # Director CAN list and update
    dir_reports = await client.get("/api/v1/management/secret-reports", headers=dir_hdr)
    assert dir_reports.status_code == 200
    assert len(dir_reports.json()) >= 2
    target_rep_id = sec_submit.json()["id"]
    upd_rep = await client.patch(
        f"/api/v1/management/secret-reports/{target_rep_id}",
        headers=dir_hdr,
        json={"status": "under_review", "director_response": "Xo'jalik mudiriga topshirildi."},
    )
    assert upd_rep.status_code == 200
    assert upd_rep.json()["status"] == "under_review"

    # 10. 1-Click Reports (JSON & downloadable CSV)
    rep_json = await client.get("/api/v1/management/reports/one-click", headers=dir_hdr)
    assert rep_json.status_code == 200
    assert rep_json.json()["total_students"] == 4
    assert rep_json.json()["total_anticheat_incidents"] >= 3

    rep_csv = await client.get(
        "/api/v1/management/reports/one-click",
        headers=dir_hdr,
        params={"format": "csv", "class_id": class_9a_id},
    )
    assert rep_csv.status_code == 200
    assert "text/csv" in rep_csv.headers["content-type"]
    assert "attachment; filename=" in rep_csv.headers["content-disposition"]
    assert "Alimov Jasur Rustamovich" in rep_csv.text

    # 11. Notifications list + mark read
    notifs = await client.get("/api/v1/notifications", headers=par_hdr)
    assert notifs.status_code == 200
    assert notifs.json()["unread_count"] >= 1
    first_notif_id = notifs.json()["items"][0]["id"]

    mark_read = await client.post(f"/api/v1/notifications/{first_notif_id}/read", headers=par_hdr)
    assert mark_read.status_code == 200
    assert mark_read.json()["is_read"] is True

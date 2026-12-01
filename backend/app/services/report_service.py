from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.academic import Grade
from app.models.ai_pedagogy import AbsenceSprava, AntiCheatViolation, ExamAttempt
from app.models.enums import AttendanceStatus, SpravaStatus, StarTxType, UserRole
from app.models.gamification import StarTransaction, StarWallet
from app.models.safety import AttendanceLog
from app.models.user_school import ClassEnrollment, ClassGroup, School, User
from app.schemas.management import OneClickReportResponse, StudentReportRow


async def build_one_click_report(
    db: AsyncSession,
    *,
    school_id: int,
    class_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> OneClickReportResponse:
    school_res = await db.execute(select(School).where(School.id == school_id))
    school = school_res.scalar_one_or_none()
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maktab topilmadi.")

    class_name: str | None = None
    if class_id is not None:
        cg_res = await db.execute(
            select(ClassGroup).where(ClassGroup.id == class_id, ClassGroup.school_id == school_id)
        )
        cg = cg_res.scalar_one_or_none()
        if cg is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
        class_name = cg.name

        students_res = await db.execute(
            select(User, ClassGroup.name)
            .join(ClassEnrollment, ClassEnrollment.student_id == User.id)
            .join(ClassGroup, ClassGroup.id == ClassEnrollment.class_id)
            .where(
                ClassEnrollment.class_id == class_id,
                ClassEnrollment.is_active.is_(True),
                User.role == UserRole.STUDENT,
            )
            .order_by(User.full_name.asc())
        )
        student_pairs = list(students_res.all())
    else:
        students_res = await db.execute(
            select(User)
            .where(User.school_id == school_id, User.role == UserRole.STUDENT)
            .order_by(User.full_name.asc())
        )
        all_students = list(students_res.scalars().all())
        enroll_res = await db.execute(
            select(ClassEnrollment.student_id, ClassGroup.name)
            .join(ClassGroup, ClassGroup.id == ClassEnrollment.class_id)
            .where(
                ClassGroup.school_id == school_id,
                ClassEnrollment.is_active.is_(True),
            )
        )
        class_by_student = {row[0]: row[1] for row in enroll_res.all()}
        student_pairs = [(s, class_by_student.get(s.id)) for s in all_students]

    student_ids = [u.id for u, _ in student_pairs]

    if not student_ids:
        return OneClickReportResponse(
            generated_at=datetime.now(timezone.utc),
            school_id=school.id,
            school_name=school.name,
            class_id=class_id,
            class_name=class_name,
            date_from=date_from,
            date_to=date_to,
            total_students=0,
            overall_attendance_rate_percent=0.0,
            overall_average_grade=None,
            total_stars_awarded=0,
            total_stars_penalties=0,
            total_exam_attempts=0,
            average_exam_score_percent=None,
            total_anticheat_incidents=0,
            active_spravkas_count=0,
            students=[],
        )

    dt_from = datetime.combine(date_from, time.min, tzinfo=timezone.utc) if date_from else None
    dt_to = datetime.combine(date_to, time.max, tzinfo=timezone.utc) if date_to else None

    # 1. Attendance logs
    att_stmt = select(AttendanceLog).where(AttendanceLog.student_id.in_(student_ids))
    if date_from:
        att_stmt = att_stmt.where(AttendanceLog.attendance_date >= date_from)
    if date_to:
        att_stmt = att_stmt.where(AttendanceLog.attendance_date <= date_to)
    att_logs = list((await db.execute(att_stmt)).scalars().all())

    # 2. Grades
    grade_stmt = select(Grade).where(Grade.student_id.in_(student_ids))
    if dt_from:
        grade_stmt = grade_stmt.where(Grade.graded_at >= dt_from)
    if dt_to:
        grade_stmt = grade_stmt.where(Grade.graded_at <= dt_to)
    grades = list((await db.execute(grade_stmt)).scalars().all())

    # 3. Star wallets & transactions
    wallets = {
        w.student_id: w
        for w in (
            await db.execute(select(StarWallet).where(StarWallet.student_id.in_(student_ids)))
        )
        .scalars()
        .all()
    }
    tx_stmt = select(StarTransaction).where(StarTransaction.student_id.in_(student_ids))
    if dt_from:
        tx_stmt = tx_stmt.where(StarTransaction.created_at >= dt_from)
    if dt_to:
        tx_stmt = tx_stmt.where(StarTransaction.created_at <= dt_to)
    star_txs = list((await db.execute(tx_stmt)).scalars().all())

    # 4. Exam attempts & Anti-cheat violations
    exam_stmt = select(ExamAttempt).where(ExamAttempt.student_id.in_(student_ids))
    if dt_from:
        exam_stmt = exam_stmt.where(ExamAttempt.started_at >= dt_from)
    if dt_to:
        exam_stmt = exam_stmt.where(ExamAttempt.started_at <= dt_to)
    attempts = list((await db.execute(exam_stmt)).scalars().all())

    vio_stmt = select(AntiCheatViolation).where(AntiCheatViolation.student_id.in_(student_ids))
    if dt_from:
        vio_stmt = vio_stmt.where(AntiCheatViolation.occurred_at >= dt_from)
    if dt_to:
        vio_stmt = vio_stmt.where(AntiCheatViolation.occurred_at <= dt_to)
    violations = list((await db.execute(vio_stmt)).scalars().all())

    # 5. Active spravkas
    spr_stmt = select(AbsenceSprava).where(
        AbsenceSprava.student_id.in_(student_ids),
        AbsenceSprava.status.in_([SpravaStatus.PENDING, SpravaStatus.APPROVED]),
    )
    if date_from:
        spr_stmt = spr_stmt.where(AbsenceSprava.absence_date >= date_from)
    if date_to:
        spr_stmt = spr_stmt.where(AbsenceSprava.absence_date <= date_to)
    active_spravkas = list((await db.execute(spr_stmt)).scalars().all())

    # Bucket per student
    att_by_stu: dict[int, list[AttendanceLog]] = {sid: [] for sid in student_ids}
    for row in att_logs:
        att_by_stu[row.student_id].append(row)

    grades_by_stu: dict[int, list[Grade]] = {sid: [] for sid in student_ids}
    for g in grades:
        grades_by_stu[g.student_id].append(g)

    tx_by_stu: dict[int, list[StarTransaction]] = {sid: [] for sid in student_ids}
    for tx in star_txs:
        tx_by_stu[tx.student_id].append(tx)

    attm_by_stu: dict[int, list[ExamAttempt]] = {sid: [] for sid in student_ids}
    for a in attempts:
        attm_by_stu[a.student_id].append(a)

    vio_by_stu: dict[int, int] = {sid: 0 for sid in student_ids}
    for v in violations:
        vio_by_stu[v.student_id] += 1

    spr_by_stu: dict[int, int] = {sid: 0 for sid in student_ids}
    for sp in active_spravkas:
        spr_by_stu[sp.student_id] += 1

    rows: list[StudentReportRow] = []
    total_att_records = 0
    total_att_positive = 0
    all_grade_scores: list[float] = []
    total_stars_awarded = 0
    total_stars_penalties = 0
    all_exam_scores: list[float] = []

    for student, stu_class_name in student_pairs:
        s_att = att_by_stu[student.id]
        present_cnt = sum(1 for a in s_att if a.status in {AttendanceStatus.PRESENT, AttendanceStatus.LATE})
        excused_cnt = sum(1 for a in s_att if a.status == AttendanceStatus.EXCUSED)
        outside_cnt = sum(1 for a in s_att if a.status == AttendanceStatus.OUTSIDE_GEOFENCE)
        att_total = len(s_att)
        att_rate = round(((present_cnt + excused_cnt) / att_total) * 100.0, 2) if att_total > 0 else 0.0

        total_att_records += att_total
        total_att_positive += present_cnt + excused_cnt

        s_grades = [g.score for g in grades_by_stu[student.id]]
        avg_grade = round(sum(s_grades) / len(s_grades), 2) if s_grades else None
        all_grade_scores.extend(s_grades)

        s_txs = tx_by_stu[student.id]
        awarded = sum(t.amount for t in s_txs if t.tx_type in {StarTxType.AWARD, StarTxType.BONUS})
        penalties = sum(abs(t.amount) for t in s_txs if t.tx_type == StarTxType.PENALTY)
        total_stars_awarded += awarded
        total_stars_penalties += penalties
        wallet = wallets.get(student.id)

        s_attempts = attm_by_stu[student.id]
        s_exam_scores = [a.score_percent for a in s_attempts if a.submitted_at is not None]
        avg_exam = round(sum(s_exam_scores) / len(s_exam_scores), 2) if s_exam_scores else None
        all_exam_scores.extend(s_exam_scores)

        rows.append(
            StudentReportRow(
                student_id=student.id,
                student_name=student.full_name,
                class_name=stu_class_name,
                attendance_records=att_total,
                present_count=present_cnt,
                excused_count=excused_cnt,
                outside_geofence_count=outside_cnt,
                attendance_rate_percent=att_rate,
                average_grade=avg_grade,
                star_balance=wallet.balance if wallet else 0,
                stars_awarded=awarded,
                stars_penalties=penalties,
                exam_attempts=len(s_attempts),
                average_exam_score=avg_exam,
                anticheat_violations=vio_by_stu[student.id],
                active_spravkas=spr_by_stu[student.id],
            )
        )

    overall_att_rate = (
        round((total_att_positive / total_att_records) * 100.0, 2)
        if total_att_records > 0
        else 0.0
    )
    overall_avg_grade = (
        round(sum(all_grade_scores) / len(all_grade_scores), 2)
        if all_grade_scores
        else None
    )
    overall_avg_exam = (
        round(sum(all_exam_scores) / len(all_exam_scores), 2)
        if all_exam_scores
        else None
    )

    return OneClickReportResponse(
        generated_at=datetime.now(timezone.utc),
        school_id=school.id,
        school_name=school.name,
        class_id=class_id,
        class_name=class_name,
        date_from=date_from,
        date_to=date_to,
        total_students=len(rows),
        overall_attendance_rate_percent=overall_att_rate,
        overall_average_grade=overall_avg_grade,
        total_stars_awarded=total_stars_awarded,
        total_stars_penalties=total_stars_penalties,
        total_exam_attempts=len(attempts),
        average_exam_score_percent=overall_avg_exam,
        total_anticheat_incidents=len(violations),
        active_spravkas_count=len(active_spravkas),
        students=rows,
    )


def render_one_click_report_csv(report: OneClickReportResponse) -> str:
    buffer = io.StringIO()
    # UTF-8 BOM for seamless Uzbek Unicode rendering in Microsoft Excel
    buffer.write("\ufeff")
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Student ID",
            "Student Name",
            "Class",
            "Attendance Records",
            "Present Count",
            "Excused Count",
            "Outside Geofence",
            "Attendance Rate (%)",
            "Average Grade",
            "Star Balance",
            "Stars Awarded",
            "Stars Penalties",
            "Exam Attempts",
            "Average Exam Score (%)",
            "Anti-Cheat Violations",
            "Active Spravkas",
        ]
    )
    for row in report.students:
        writer.writerow(
            [
                row.student_id,
                row.student_name,
                row.class_name or "",
                row.attendance_records,
                row.present_count,
                row.excused_count,
                row.outside_geofence_count,
                row.attendance_rate_percent,
                row.average_grade if row.average_grade is not None else "",
                row.star_balance,
                row.stars_awarded,
                row.stars_penalties,
                row.exam_attempts,
                row.average_exam_score if row.average_exam_score is not None else "",
                row.anticheat_violations,
                row.active_spravkas,
            ]
        )
    return buffer.getvalue()

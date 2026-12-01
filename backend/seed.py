"""Seed script for 'Mening Maktabim' (Smart School OS).

Populates realistic, structured Uzbek school data across all tables so every
endpoint (Kundalik journal, Jonli raspisaniye, Sirli baho, Star Shop, Weekly
Bronze Leaderboard, AI Notes-to-Test, Anti-Cheat, Online Spravka + AI Tutor,
GPS Check-in, Free-Time Radar, SOS, Maxfiy Ariza, 1-Click Reports, Notifications)
works immediately on real PostgreSQL database records.

Usage:
    python seed.py
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.core.security import generate_anonymous_sender_reference, hash_password
from app.db.session import AsyncSessionLocal, engine, init_db
from app.models.academic import (
    Grade,
    Homework,
    HomeworkSubmission,
    Lesson,
    TeacherLeaveRequest,
    TimetableSlot,
)
from app.models.ai_pedagogy import (
    AbsenceSprava,
    AntiCheatViolation,
    CatchUpQuiz,
    Exam,
    ExamAttempt,
    ExamQuestion,
    NoteSubmission,
)
from app.models.enums import (
    AttendanceStatus,
    ExamStatus,
    GradeType,
    HomeworkSubmissionStatus,
    LeaveStatus,
    NotificationPriority,
    NotificationType,
    SecretReportCategory,
    SecretReportStatus,
    SOSStatus,
    SpravaStatus,
    StarTxType,
    UserRole,
    ViolationType,
)
from app.models.gamification import StarTransaction, StarWallet, StudentProgress
from app.models.management import Notification, SecretReport
from app.models.safety import AttendanceLog, SOSAlert
from app.models.user_school import (
    ClassEnrollment,
    ClassGroup,
    ParentStudentLink,
    School,
    Subject,
    SubjectAssignment,
    User,
)
from app.services.attendance_service import get_school_local_now, haversine_distance_meters
from app.services.gamification_service import compute_weekly_leaderboard


async def seed_database() -> None:
    await init_db()

    async with AsyncSessionLocal() as db:
        existing_school = (
            await db.execute(select(School).where(School.code == "TSH-YUN-051"))
        ).scalar_one_or_none()
        if existing_school is not None:
            print("[seed] School 'TSH-YUN-051' already exists. Skipping duplicate seed.")
            return

        now_utc = datetime.now(timezone.utc)
        local_now = get_school_local_now()
        today = local_now.date()
        yesterday = today - timedelta(days=1)

        # 1. School (Tashkent, Yunusobod)
        school = School(
            name="Toshkent shahar Yunusobod tumani 51-sonli ixtisoslashtirilgan umumta'lim maktabi",
            code="TSH-YUN-051",
            region="Toshkent shahri",
            district="Yunusobod tumani",
            address="Amir Temur shoh ko'chasi, 108-uy, Toshkent",
            phone="+998712345151",
            latitude=settings.SCHOOL_DEFAULT_LAT,
            longitude=settings.SCHOOL_DEFAULT_LON,
            geofence_radius_meters=settings.SCHOOL_RADIUS_METERS,
            is_active=True,
        )
        db.add(school)
        await db.flush()

        # 2. Users (Director, Teachers, Students, Parents)
        director = User(
            school_id=school.id,
            email="director@maktab51.uz",
            phone="+998901000001",
            full_name="Rustamov Bahodir Karimovich",
            hashed_password=hash_password("Director123!"),
            role=UserRole.DIRECTOR,
        )
        teacher_math = User(
            school_id=school.id,
            email="matematika@maktab51.uz",
            phone="+998901000011",
            full_name="Karimova Malika Toshpulatovna",
            hashed_password=hash_password("Teacher123!"),
            role=UserRole.TEACHER,
        )
        teacher_phys = User(
            school_id=school.id,
            email="fizika@maktab51.uz",
            phone="+998901000012",
            full_name="Toshmatov Sardorbek Alisherovich",
            hashed_password=hash_password("Teacher123!"),
            role=UserRole.TEACHER,
        )
        teacher_eng = User(
            school_id=school.id,
            email="ingliz@maktab51.uz",
            phone="+998901000013",
            full_name="Nazarova Dilnoza Baxtiyorovna",
            hashed_password=hash_password("Teacher123!"),
            role=UserRole.TEACHER,
        )

        student_jasur = User(
            school_id=school.id,
            email="jasur@maktab51.uz",
            phone="+998901000101",
            full_name="Alimov Jasur Rustamovich",
            hashed_password=hash_password("Student123!"),
            role=UserRole.STUDENT,
        )
        student_madina = User(
            school_id=school.id,
            email="madina@maktab51.uz",
            phone="+998901000102",
            full_name="Qodirova Madina Akmalovna",
            hashed_password=hash_password("Student123!"),
            role=UserRole.STUDENT,
        )
        student_azizbek = User(
            school_id=school.id,
            email="azizbek@maktab51.uz",
            phone="+998901000103",
            full_name="Usmonov Azizbek Farhodovich",
            hashed_password=hash_password("Student123!"),
            role=UserRole.STUDENT,
        )
        student_sevara = User(
            school_id=school.id,
            email="sevara@maktab51.uz",
            phone="+998901000104",
            full_name="Xolmatova Sevara Shavkatovna",
            hashed_password=hash_password("Student123!"),
            role=UserRole.STUDENT,
        )

        parent_jasur = User(
            school_id=school.id,
            email="otaona.jasur@maktab51.uz",
            phone="+998901000201",
            full_name="Alimova Gulnora Shuxratovna",
            hashed_password=hash_password("Parent123!"),
            role=UserRole.PARENT,
        )
        parent_madina = User(
            school_id=school.id,
            email="otaona.madina@maktab51.uz",
            phone="+998901000202",
            full_name="Qodirov Akmaljon Sobirovich",
            hashed_password=hash_password("Parent123!"),
            role=UserRole.PARENT,
        )

        db.add_all(
            [
                director,
                teacher_math,
                teacher_phys,
                teacher_eng,
                student_jasur,
                student_madina,
                student_azizbek,
                student_sevara,
                parent_jasur,
                parent_madina,
            ]
        )
        await db.flush()

        # 3. Parent-Student Links
        db.add_all(
            [
                ParentStudentLink(
                    parent_id=parent_jasur.id,
                    student_id=student_jasur.id,
                    relationship_type="ona",
                ),
                ParentStudentLink(
                    parent_id=parent_madina.id,
                    student_id=student_madina.id,
                    relationship_type="ota",
                ),
            ]
        )

        # 4. Classes & Enrollments
        class_9a = ClassGroup(
            school_id=school.id,
            name="9-A",
            grade_level=9,
            academic_year="2025-2026",
            homeroom_teacher_id=teacher_math.id,
        )
        class_9b = ClassGroup(
            school_id=school.id,
            name="9-B",
            grade_level=9,
            academic_year="2025-2026",
            homeroom_teacher_id=teacher_phys.id,
        )
        db.add_all([class_9a, class_9b])
        await db.flush()

        db.add_all(
            [
                ClassEnrollment(class_id=class_9a.id, student_id=student_jasur.id),
                ClassEnrollment(class_id=class_9a.id, student_id=student_madina.id),
                ClassEnrollment(class_id=class_9a.id, student_id=student_azizbek.id),
                ClassEnrollment(class_id=class_9b.id, student_id=student_sevara.id),
            ]
        )

        # 5. Subjects & Subject Assignments
        subj_math = Subject(
            school_id=school.id,
            name="Matematika (Algebra va Geometriya)",
            code="MATH",
            description="9-sinf algebra, tenglamalar va geometriya asoslari",
        )
        subj_phys = Subject(
            school_id=school.id,
            name="Fizika",
            code="PHYS",
            description="Mexanika, dinamika va elektr qonunlari",
        )
        subj_info = Subject(
            school_id=school.id,
            name="Informatika va AT",
            code="INFO",
            description="Python dasturlash asoslari va algoritmlar",
        )
        subj_eng = Subject(
            school_id=school.id,
            name="Ingliz tili",
            code="ENG",
            description="B1/B2 darajadagi grammatika va muloqot",
        )
        subj_hist = Subject(
            school_id=school.id,
            name="O'zbekiston tarixi",
            code="HIST",
            description="Temuriylar davri va yangi davr tarixi",
        )
        db.add_all([subj_math, subj_phys, subj_info, subj_eng, subj_hist])
        await db.flush()

        db.add_all(
            [
                SubjectAssignment(class_id=class_9a.id, subject_id=subj_math.id, teacher_id=teacher_math.id),
                SubjectAssignment(class_id=class_9a.id, subject_id=subj_phys.id, teacher_id=teacher_phys.id),
                SubjectAssignment(class_id=class_9a.id, subject_id=subj_info.id, teacher_id=teacher_phys.id),
                SubjectAssignment(class_id=class_9a.id, subject_id=subj_eng.id, teacher_id=teacher_eng.id),
                SubjectAssignment(class_id=class_9a.id, subject_id=subj_hist.id, teacher_id=teacher_eng.id),
                SubjectAssignment(class_id=class_9b.id, subject_id=subj_math.id, teacher_id=teacher_math.id),
                SubjectAssignment(class_id=class_9b.id, subject_id=subj_phys.id, teacher_id=teacher_phys.id),
            ]
        )

        # 6. Jonli Raspisaniye (Mon-Sat timetable for 9-A & 9-B)
        period_times = {
            1: (time(8, 30), time(9, 15)),
            2: (time(9, 25), time(10, 10)),
            3: (time(10, 30), time(11, 15)),
            4: (time(11, 25), time(12, 10)),
            5: (time(12, 20), time(13, 5)),
        }
        timetable_slots: list[TimetableSlot] = []
        for day in range(1, 7):  # Monday..Saturday
            day_plan_9a = [
                (1, subj_math.id, teacher_math.id, "204"),
                (2, subj_phys.id, teacher_phys.id, "305"),
                (3, subj_info.id, teacher_phys.id, "112-IT"),
                (4, subj_eng.id, teacher_eng.id, "210"),
                (5, subj_hist.id, teacher_eng.id, "108"),
            ]
            for period, subj_id, t_id, room in day_plan_9a:
                st, et = period_times[period]
                timetable_slots.append(
                    TimetableSlot(
                        school_id=school.id,
                        class_id=class_9a.id,
                        subject_id=subj_id,
                        teacher_id=t_id,
                        day_of_week=day,
                        period_number=period,
                        start_time=st,
                        end_time=et,
                        room=room,
                    )
                )
            # 9-B sample schedule
            timetable_slots.append(
                TimetableSlot(
                    school_id=school.id,
                    class_id=class_9b.id,
                    subject_id=subj_phys.id,
                    teacher_id=teacher_phys.id,
                    day_of_week=day,
                    period_number=1,
                    start_time=period_times[1][0],
                    end_time=period_times[1][1],
                    room="305",
                )
            )
        db.add_all(timetable_slots)
        await db.flush()

        # 7. Lessons & Homeworks
        lesson_math = Lesson(
            school_id=school.id,
            class_id=class_9a.id,
            subject_id=subj_math.id,
            teacher_id=teacher_math.id,
            timetable_slot_id=timetable_slots[0].id,
            lesson_date=today,
            topic="Kvadrat tenglamalar va Diskriminant formulasi",
            description="ax^2 + bx + c = 0 ko'rinishidagi kvadrat tenglamalarni D = b^2 - 4ac orqali yechish va Viyet teoremasi.",
            materials_url="https://maktab51.uz/materials/9a-kvadrat-tenglamalar.pdf",
        )
        lesson_phys = Lesson(
            school_id=school.id,
            class_id=class_9a.id,
            subject_id=subj_phys.id,
            teacher_id=teacher_phys.id,
            timetable_slot_id=timetable_slots[1].id,
            lesson_date=yesterday,
            topic="Nyutonning uchta harakat qonuni",
            description="Inersiya qonuni, F = m*a dinamika asosiy qonuni va ta'sir-aks ta'sir kuchlari.",
            materials_url="https://maktab51.uz/materials/9a-nyuton-qonunlari.pdf",
        )
        lesson_info = Lesson(
            school_id=school.id,
            class_id=class_9a.id,
            subject_id=subj_info.id,
            teacher_id=teacher_phys.id,
            timetable_slot_id=timetable_slots[2].id,
            lesson_date=today,
            topic="Python dasturlash tilida funksiyalar va ro'yxatlar",
            description="def operatori, parametrlar, return qiymatlar va list comprehension usullari.",
        )
        db.add_all([lesson_math, lesson_phys, lesson_info])
        await db.flush()

        hw_math = Homework(
            school_id=school.id,
            lesson_id=lesson_math.id,
            class_id=class_9a.id,
            subject_id=subj_math.id,
            teacher_id=teacher_math.id,
            title="Kvadrat tenglamalar: 15-24 misollar",
            description="Darslikning 68-betidagi 15 dan 24 gacha bo'lgan tenglamalarni diskriminant usulida yeching.",
            due_date=now_utc + timedelta(days=2),
            max_score=5,
        )
        db.add(hw_math)
        await db.flush()

        db.add(
            HomeworkSubmission(
                homework_id=hw_math.id,
                student_id=student_jasur.id,
                content_text="Barcha 10 ta tenglama D = b^2 - 4ac formulasi bilan yechildi va tekshirildi.",
                status=HomeworkSubmissionStatus.GRADED,
                teacher_score=5.0,
                teacher_feedback="A'lo darajada va tartibli bajarilgan!",
                graded_at=now_utc - timedelta(hours=2),
            )
        )

        # 8. Grades (including Sirli baho & boost-eligible grade)
        grades = [
            Grade(
                school_id=school.id,
                student_id=student_jasur.id,
                class_id=class_9a.id,
                subject_id=subj_math.id,
                teacher_id=teacher_math.id,
                lesson_id=lesson_math.id,
                grade_type=GradeType.LESSON,
                score=4.0,
                quarter=2,
                comment="Yaxshi yechdi, lekin bitta ishorada kichik xato bo'ldi.",
                is_mystery=False,
                is_revealed=True,
                revealed_at=now_utc - timedelta(hours=3),
            ),
            Grade(
                school_id=school.id,
                student_id=student_jasur.id,
                class_id=class_9a.id,
                subject_id=subj_phys.id,
                teacher_id=teacher_phys.id,
                lesson_id=lesson_phys.id,
                grade_type=GradeType.CONTROL,
                score=5.0,
                quarter=2,
                comment="Nazorat ishida barcha masalalarni mukammal bajardingiz!",
                is_mystery=True,
                is_revealed=False,
                revealed_at=None,
            ),
            Grade(
                school_id=school.id,
                student_id=student_madina.id,
                class_id=class_9a.id,
                subject_id=subj_math.id,
                teacher_id=teacher_math.id,
                lesson_id=lesson_math.id,
                grade_type=GradeType.QUARTER,
                score=5.0,
                quarter=2,
                comment="Chorak yakuniy bahosi — namunali o'zlashtirish.",
                is_mystery=False,
                is_revealed=True,
                revealed_at=now_utc - timedelta(days=1),
            ),
            Grade(
                school_id=school.id,
                student_id=student_azizbek.id,
                class_id=class_9a.id,
                subject_id=subj_info.id,
                teacher_id=teacher_phys.id,
                lesson_id=lesson_info.id,
                grade_type=GradeType.LESSON,
                score=3.0,
                quarter=2,
                comment="Python funksiyalari bo'yicha qo'shimcha mashq kerak.",
                is_mystery=False,
                is_revealed=True,
                revealed_at=now_utc - timedelta(hours=5),
            ),
            Grade(
                school_id=school.id,
                student_id=student_sevara.id,
                class_id=class_9b.id,
                subject_id=subj_phys.id,
                teacher_id=teacher_phys.id,
                grade_type=GradeType.EXAM,
                score=5.0,
                quarter=2,
                comment="A'lo natija!",
                is_mystery=False,
                is_revealed=True,
                revealed_at=now_utc - timedelta(hours=4),
            ),
        ]
        db.add_all(grades)
        await db.flush()

        # 9. Teacher Leave Request
        leave_req = TeacherLeaveRequest(
            school_id=school.id,
            teacher_id=teacher_eng.id,
            leave_date=today + timedelta(days=1),
            period_numbers=[4, 5],
            reason="Tuman xalq ta'limi bo'limidagi seminar va malaka oshirish yig'ilishi.",
            substitute_teacher_id=teacher_math.id,
            status=LeaveStatus.PENDING,
        )
        db.add(leave_req)

        # 10. Gamification: StarWallets, StarTransactions & StudentProgress
        wallet_jasur = StarWallet(
            student_id=student_jasur.id,
            balance=35,
            total_earned=40,
            total_spent=0,
            total_penalties=5,
        )
        wallet_madina = StarWallet(
            student_id=student_madina.id,
            balance=28,
            total_earned=28,
            total_spent=0,
            total_penalties=0,
        )
        wallet_azizbek = StarWallet(
            student_id=student_azizbek.id,
            balance=12,
            total_earned=17,
            total_spent=0,
            total_penalties=5,
        )
        wallet_sevara = StarWallet(
            student_id=student_sevara.id,
            balance=22,
            total_earned=22,
            total_spent=0,
            total_penalties=0,
        )
        db.add_all([wallet_jasur, wallet_madina, wallet_azizbek, wallet_sevara])
        await db.flush()

        db.add_all(
            [
                StarTransaction(
                    wallet_id=wallet_jasur.id,
                    student_id=student_jasur.id,
                    actor_id=teacher_math.id,
                    class_id=class_9a.id,
                    tx_type=StarTxType.AWARD,
                    amount=25,
                    reason="Olimpiada masalasini doskada to'g'ri yechib bergani uchun",
                ),
                StarTransaction(
                    wallet_id=wallet_jasur.id,
                    student_id=student_jasur.id,
                    actor_id=teacher_phys.id,
                    class_id=class_9a.id,
                    tx_type=StarTxType.AWARD,
                    amount=15,
                    reason="Laboratoriya ishida faol qatnashgani uchun",
                ),
                StarTransaction(
                    wallet_id=wallet_jasur.id,
                    student_id=student_jasur.id,
                    actor_id=teacher_eng.id,
                    class_id=class_9a.id,
                    tx_type=StarTxType.PENALTY,
                    amount=-5,
                    reason="Jarima: Lug'at daftarini uyga unutib qoldirgani uchun",
                ),
                StarTransaction(
                    wallet_id=wallet_madina.id,
                    student_id=student_madina.id,
                    actor_id=teacher_math.id,
                    class_id=class_9a.id,
                    tx_type=StarTxType.AWARD,
                    amount=28,
                    reason="Barcha uyga vazifalarni o'z vaqtida va xatosiz bajargani uchun",
                ),
                StarTransaction(
                    wallet_id=wallet_azizbek.id,
                    student_id=student_azizbek.id,
                    actor_id=teacher_phys.id,
                    class_id=class_9a.id,
                    tx_type=StarTxType.AWARD,
                    amount=17,
                    reason="Python amaliy mashg'ulotida faol ishtirok",
                ),
                StarTransaction(
                    wallet_id=wallet_azizbek.id,
                    student_id=student_azizbek.id,
                    actor_id=teacher_phys.id,
                    class_id=class_9a.id,
                    tx_type=StarTxType.PENALTY,
                    amount=-5,
                    reason="Jarima: Darsga 10 daqiqa kechikib kelgani uchun",
                ),
                StarTransaction(
                    wallet_id=wallet_sevara.id,
                    student_id=student_sevara.id,
                    actor_id=teacher_phys.id,
                    class_id=class_9b.id,
                    tx_type=StarTxType.AWARD,
                    amount=22,
                    reason="Fizika nazorat ishida eng yuqori natija",
                ),
            ]
        )

        db.add_all(
            [
                StudentProgress(
                    student_id=student_jasur.id,
                    xp=280,
                    level=3,
                    current_streak=5,
                    longest_streak=9,
                    last_activity_date=today,
                    completed_tasks_count=8,
                    completed_exams_count=3,
                ),
                StudentProgress(
                    student_id=student_madina.id,
                    xp=310,
                    level=4,
                    current_streak=7,
                    longest_streak=12,
                    last_activity_date=today,
                    completed_tasks_count=10,
                    completed_exams_count=4,
                ),
                StudentProgress(
                    student_id=student_azizbek.id,
                    xp=125,
                    level=2,
                    current_streak=2,
                    longest_streak=4,
                    last_activity_date=yesterday,
                    completed_tasks_count=4,
                    completed_exams_count=1,
                ),
                StudentProgress(
                    student_id=student_sevara.id,
                    xp=240,
                    level=3,
                    current_streak=4,
                    longest_streak=6,
                    last_activity_date=today,
                    completed_tasks_count=6,
                    completed_exams_count=2,
                ),
            ]
        )
        await db.flush()

        # Compute weekly Bronze Status leaderboard dynamically on seeded data
        await compute_weekly_leaderboard(db, class_id=class_9a.id, dispatch_notifications=True)

        # 11. AI Pedagogy: NoteSubmission, Exam (10 questions), Attempt & AntiCheatViolation
        note_sub = NoteSubmission(
            school_id=school.id,
            student_id=student_jasur.id,
            subject_id=subj_math.id,
            class_id=class_9a.id,
            title="Kvadrat tenglamalar va Diskriminant konspekti",
            note_text=(
                "Kvadrat tenglama ax^2 + bx + c = 0 ko'rinishida yoziladi, bunda a != 0. "
                "Diskriminant D = b^2 - 4ac formulasi bilan hisoblanadi. "
                "Agar D > 0 bo'lsa tenglama 2 ta haqiqiy ildizga ega, D = 0 bo'lsa 1 ta ildizga, "
                "D < 0 bo'lsa haqiqiy ildizga ega emas. Viyet teoremasiga ko'ra keltirilgan kvadrat "
                "tenglama ildizlari yig'indisi -p ga, ko'paytmasi q ga teng."
            ),
            ai_provider_used="seed_curriculum",
            generation_mode="deterministic_fallback",
        )
        db.add(note_sub)
        await db.flush()

        seeded_exam = Exam(
            school_id=school.id,
            note_submission_id=note_sub.id,
            subject_id=subj_math.id,
            class_id=class_9a.id,
            created_by_id=student_jasur.id,
            student_id=student_jasur.id,
            title="AI Test: Kvadrat tenglamalar va Diskriminant",
            description="9-A sinf Matematika konspekti asosida 10 savollik nazorat testi.",
            max_violations=2,
            time_limit_minutes=20,
            ai_provider_used="seed_curriculum",
            generation_mode="deterministic_fallback",
        )
        db.add(seeded_exam)
        await db.flush()

        math_questions = [
            ("Kvadrat tenglamaning umumiy ko'rinishi qaysi?", ["ax^2 + bx + c = 0 (a != 0)", "ax + b = 0", "ax^3 + c = 0", "a/x + b = 0"], 0, "Kvadrat tenglamada a koeffitsiyent 0 ga teng bo'lmasligi shart."),
            ("Diskriminant formulasi to'g'ri yozilgan javobni toping:", ["D = b^2 + 4ac", "D = b^2 - 4ac", "D = 4b - ac", "D = b - 4ac"], 1, "Diskriminant D = b^2 - 4ac formula orqali topiladi."),
            ("Agar D > 0 bo'lsa kvadrat tenglama nechta haqiqiy ildizga ega?", ["0 ta", "1 ta", "2 ta", "Cheksiz"], 2, "D > 0 bo'lganda ikkita har xil haqiqiy ildiz mavjud."),
            ("Agar D = 0 bo'lsa tenglama nechta haqiqiy ildizga ega?", ["1 ta (takroriy)", "2 ta har xil", "0 ta", "3 ta"], 0, "D = 0 bo'lganda x = -b / (2a) bitta ildiz chiqadi."),
            ("Agar D < 0 bo'lsa haqiqiy sonlar to'plamida ildizlar soni:", ["2 ta", "1 ta", "Mavjud emas (0 ta)", "Cheksiz"], 2, "Manfiy diskriminantda haqiqiy ildiz yo'q."),
            ("x^2 - 5x + 6 = 0 tenglamaning ildizlarini toping:", ["2 va 3", "-2 va -3", "1 va 6", "-1 va 6"], 0, "Viyet teoremasiga ko'ra 2 + 3 = 5 va 2 * 3 = 6."),
            ("Keltirilgan kvadrat tenglamada a koeffitsiyent nechaga teng?", ["0", "1", "-1", "2"], 1, "Keltirilgan kvadrat tenglama x^2 + px + q = 0 ko'rinishida bo'ladi."),
            ("Viyet teoremasiga ko'ra x^2 + px + q = 0 da x1 + x2 nimaga teng?", ["p", "-p", "q", "-q"], 1, "Ildizlar yig'indisi qarama-qarshi ishorali ikkinchi koeffitsiyentga (-p) teng."),
            ("Viyet teoremasiga ko'ra x^2 + px + q = 0 da x1 * x2 nimaga teng?", ["p", "-p", "q", "-q"], 2, "Ildizlar ko'paytmasi ozod had q ga teng."),
            ("x^2 - 9 = 0 chala kvadrat tenglamaning ildizlari qaysilar?", ["3 va -3", "9 va -9", "Faqat 3", "0 va 9"], 0, "x^2 = 9 bo'lgani uchun x = +3 va x = -3."),
        ]
        created_eqs: list[ExamQuestion] = []
        for idx, (q_text, opts, corr, expl) in enumerate(math_questions, start=1):
            eq = ExamQuestion(
                exam_id=seeded_exam.id,
                question_index=idx,
                question_text=q_text,
                options=opts,
                correct_option_index=corr,
                explanation=expl,
            )
            db.add(eq)
            created_eqs.append(eq)
        await db.flush()

        # Jasur completed exam cleanly (90%), Azizbek had an anti-cheat violation
        db.add(
            ExamAttempt(
                exam_id=seeded_exam.id,
                student_id=student_jasur.id,
                status=ExamStatus.SUBMITTED,
                started_at=now_utc - timedelta(hours=4),
                submitted_at=now_utc - timedelta(hours=3, minutes=45),
                answers={str(q.id): q.correct_option_index for q in created_eqs[:9]},
                correct_count=9,
                total_questions=10,
                score_percent=90.0,
                grade_equivalent=5.0,
                violation_count=0,
            )
        )
        aziz_attempt = ExamAttempt(
            exam_id=seeded_exam.id,
            student_id=student_azizbek.id,
            status=ExamStatus.IN_PROGRESS,
            started_at=now_utc - timedelta(hours=1),
            total_questions=10,
            violation_count=1,
        )
        db.add(aziz_attempt)
        await db.flush()

        db.add(
            AntiCheatViolation(
                attempt_id=aziz_attempt.id,
                exam_id=seeded_exam.id,
                student_id=student_azizbek.id,
                violation_type=ViolationType.TAB_SWITCH,
                details="O'quvchi test vaqtida boshqa brauzer oynasiga o'tdi (1/2 ogohlantirish).",
            )
        )

        # 12. Online Spravka & AI Tutor CatchUpQuiz
        spravka = AbsenceSprava(
            school_id=school.id,
            student_id=student_madina.id,
            submitted_by_id=parent_madina.id,
            lesson_id=lesson_phys.id,
            subject_id=subj_phys.id,
            absence_date=yesterday,
            reason="Shifokor ko'rigi va shamollash sababli bir kunlik uy sharoitida davolanish.",
            document_reference="MED-UZ-2026-009841 (Yunusobod 14-oilaviy poliklinika)",
            status=SpravaStatus.APPROVED,
            catchup_summary=(
                "### Nyutonning harakat qonunlari bo'yicha qisqacha konspekt\n"
                "1. **Birinchi qonun (Inersiya):** Tashqi kuchlar yig'indisi nol bo'lsa, jism tinch yoki to'g'ri chiziqli tekis harakatini saqlaydi.\n"
                "2. **Ikkinchi qonun (F = m * a):** Jismning tezlanishi unga ta'sir etuvchi kuchga to'g'ri, massasiga teskari proporsional.\n"
                "3. **Uchinchi qonun (F12 = -F21):** Ikki jism bir-biriga miqdor jihatdan teng va qarama-qarshi yo'nalgan kuchlar bilan ta'sir qiladi."
            ),
            ai_provider_used="seed_curriculum",
            generation_mode="deterministic_fallback",
        )
        db.add(spravka)
        await db.flush()

        db.add(
            CatchUpQuiz(
                spravka_id=spravka.id,
                student_id=student_madina.id,
                topic=lesson_phys.topic,
                questions=[
                    {
                        "question_index": 1,
                        "question_text": "Nyutonning birinchi qonuni yana qanday nomlanadi?",
                        "options": ["Inersiya qonuni", "Gravitatsiya qonuni", "Energiya qonuni", "Bosim qonuni"],
                        "correct_option_index": 0,
                        "explanation": "Birinchi qonun jismlarning inersiya xossasini ifodalaydi.",
                    },
                    {
                        "question_index": 2,
                        "question_text": "Nyutonning ikkinchi qonuni formulasi qaysi?",
                        "options": ["F = m / a", "F = m * a", "F = a / m", "F = m * v"],
                        "correct_option_index": 1,
                        "explanation": "Kuch massa va tezlanish ko'paytmasiga teng: F = m * a.",
                    },
                    {
                        "question_index": 3,
                        "question_text": "SI tizimida kuchning o'lchov birligi nima?",
                        "options": ["Joul (J)", "Vatt (W)", "Nyuton (N)", "Paskal (Pa)"],
                        "correct_option_index": 2,
                        "explanation": "1 N = 1 kg * m / s^2.",
                    },
                    {
                        "question_index": 4,
                        "question_text": "Ta'sir va aks ta'sir kuchlari qanday xususiyatga ega?",
                        "options": ["Bir yo'nalishda", "Teng va qarama-qarshi yo'nalishda", "Biri nolga teng", "Faqat tinch holatda"],
                        "correct_option_index": 1,
                        "explanation": "Nyutonning 3-qonuniga ko'ra F12 = -F21.",
                    },
                    {
                        "question_index": 5,
                        "question_text": "Massasi 2 kg jismga 10 N kuch ta'sir qilsa tezlanishi nechaga teng?",
                        "options": ["2 m/s^2", "5 m/s^2", "20 m/s^2", "0.2 m/s^2"],
                        "correct_option_index": 1,
                        "explanation": "a = F / m = 10 / 2 = 5 m/s^2.",
                    },
                ],
                is_completed=False,
            )
        )

        # 13. Safety: GPS Attendance Logs & Sample SOS Alert
        jasur_lat, jasur_lon = school.latitude + 0.0002, school.longitude + 0.0001
        jasur_dist = haversine_distance_meters(jasur_lat, jasur_lon, school.latitude, school.longitude)

        aziz_lat, aziz_lon = school.latitude + 0.0045, school.longitude + 0.0030
        aziz_dist = haversine_distance_meters(aziz_lat, aziz_lon, school.latitude, school.longitude)

        db.add_all(
            [
                AttendanceLog(
                    school_id=school.id,
                    student_id=student_jasur.id,
                    class_id=class_9a.id,
                    attendance_date=today,
                    check_in_time=now_utc - timedelta(hours=1),
                    latitude=jasur_lat,
                    longitude=jasur_lon,
                    accuracy_meters=8.5,
                    distance_meters=jasur_dist,
                    status=AttendanceStatus.PRESENT,
                    source="gps_checkin",
                    note="Men Keldim — asosiy kirish darvozasi",
                    recorded_by_id=student_jasur.id,
                ),
                AttendanceLog(
                    school_id=school.id,
                    student_id=student_madina.id,
                    class_id=class_9a.id,
                    attendance_date=yesterday,
                    check_in_time=now_utc - timedelta(days=1),
                    status=AttendanceStatus.EXCUSED,
                    source="spravka",
                    note=f"Online Spravka #{spravka.id}",
                    recorded_by_id=parent_madina.id,
                ),
                AttendanceLog(
                    school_id=school.id,
                    student_id=student_azizbek.id,
                    class_id=class_9a.id,
                    attendance_date=today,
                    check_in_time=now_utc - timedelta(minutes=45),
                    latitude=aziz_lat,
                    longitude=aziz_lon,
                    accuracy_meters=15.0,
                    distance_meters=aziz_dist,
                    status=AttendanceStatus.OUTSIDE_GEOFENCE,
                    source="gps_checkin",
                    note="Maktab hududidan tashqarida check-in",
                    recorded_by_id=student_azizbek.id,
                ),
            ]
        )

        db.add(
            SOSAlert(
                school_id=school.id,
                student_id=student_azizbek.id,
                latitude=aziz_lat,
                longitude=aziz_lon,
                message="Sinov xabari: maktab yaqinidagi chorrahada svetofor ishlamayapti.",
                status=SOSStatus.RESOLVED,
                acknowledged_by_id=director.id,
                acknowledged_at=now_utc - timedelta(minutes=30),
            )
        )

        # 14. Secret Report ('Maxfiy Ariza') — strictly anonymized
        sender_hash, masked_ref = generate_anonymous_sender_reference(student_azizbek.id)
        db.add(
            SecretReport(
                school_id=school.id,
                sender_token_hash=sender_hash,
                masked_sender_ref=masked_ref,
                category=SecretReportCategory.FACILITY,
                subject_title="2-qavat koridoridagi yoritish va sport zali kiyinish xonasi",
                content=(
                    "Assalomu alaykum hurmatli direktor. 2-qavatdagi ikkita chiroq miltillab qolgan "
                    "va sport zali kiyinish xonasining eshik qulfi yaxshi yopilmayapti. "
                    "Iltimos, xo'jalik bo'limi ko'rib chiqsa yaxshi bo'lardi."
                ),
                status=SecretReportStatus.NEW,
            )
        )

        # 15. Initial Notifications
        db.add_all(
            [
                Notification(
                    school_id=school.id,
                    recipient_id=student_jasur.id,
                    sender_id=teacher_phys.id,
                    notification_type=NotificationType.MYSTERY_GRADE,
                    priority=NotificationPriority.NORMAL,
                    title="Sizga 'Sirli baho' qo'yildi!",
                    message="Toshmatov Sardorbek Fizika nazorat ishidan sirli baho qo'ydi. Ochish uchun bosing!",
                ),
                Notification(
                    school_id=school.id,
                    recipient_id=parent_jasur.id,
                    sender_id=student_jasur.id,
                    notification_type=NotificationType.ATTENDANCE,
                    priority=NotificationPriority.NORMAL,
                    title="Men Keldim: Alimov Jasur maktabga yetib keldi",
                    message=f"Alimov Jasur maktab hududida ({jasur_dist:.1f} m) ro'yxatdan o'tdi.",
                ),
                Notification(
                    school_id=school.id,
                    recipient_id=director.id,
                    sender_id=None,
                    notification_type=NotificationType.SECRET_REPORT,
                    priority=NotificationPriority.HIGH,
                    title=f"Yangi 'Maxfiy Ariza' ({masked_ref})",
                    message="Yangi anonim murojaat kelib tushdi. Faqat direktor ko'ra oladi.",
                ),
                Notification(
                    school_id=school.id,
                    recipient_id=director.id,
                    sender_id=teacher_eng.id,
                    notification_type=NotificationType.LEAVE_ALERT,
                    priority=NotificationPriority.HIGH,
                    title="O'qituvchi ruxsat so'rovi: Nazarova Dilnoza",
                    message="Nazarova Dilnoza ertangi 4-5-soat darslar uchun ruxsat so'radi.",
                ),
            ]
        )

        await db.commit()

        print("=" * 72)
        print("Mening Maktabim (Smart School OS) — Seed completed successfully!")
        print("=" * 72)
        print(f"School: {school.name} (ID={school.id}, Code={school.code})")
        print("Demo Accounts:")
        print("  Director : director@maktab51.uz     / Director123!")
        print("  Teacher 1: matematika@maktab51.uz   / Teacher123!")
        print("  Teacher 2: fizika@maktab51.uz       / Teacher123!")
        print("  Teacher 3: ingliz@maktab51.uz       / Teacher123!")
        print("  Student 1: jasur@maktab51.uz        / Student123!  (9-A, 35 stars, mystery grade)")
        print("  Student 2: madina@maktab51.uz       / Student123!  (9-A, spravka + catch-up quiz)")
        print("  Student 3: azizbek@maktab51.uz      / Student123!  (9-A)")
        print("  Student 4: sevara@maktab51.uz       / Student123!  (9-B)")
        print("  Parent 1 : otaona.jasur@maktab51.uz / Parent123!   (Jasur's mother)")
        print("  Parent 2 : otaona.madina@maktab51.uz/ Parent123!   (Madina's father)")
        print("=" * 72)


async def _run_cli() -> None:
    try:
        await seed_database()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run_cli())

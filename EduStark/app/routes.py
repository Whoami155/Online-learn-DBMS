from datetime import datetime

from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.exceptions import RequestEntityTooLarge

from .file_utils import delete_stored_file, save_upload
from .models import (
    Assignment,
    Course,
    DiscussionPost,
    Quiz,
    QuizAnswer,
    QuizAttempt,
    QuizChoice,
    QuizQuestion,
    Submission,
    User,
    db,
)


def register_routes(app):
    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_e):
        flash("File too large. Maximum upload size is 16 MB.", "danger")
        return redirect(request.referrer or url_for("index")), 303

    @app.route("/")
    def index():
        courses = Course.query.order_by(Course.created_at.desc()).limit(6).all()
        return render_template("index.html", courses=courses)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            role = request.form.get("role", "student")

            if not all([name, email, password]):
                flash("Please fill all required fields.", "danger")
                return render_template("auth/register.html")

            if User.query.filter_by(email=email).first():
                flash("Email already exists.", "warning")
                return render_template("auth/register.html")

            user = User(name=name, email=email, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Account created. You can log in now.", "success")
            return redirect(url_for("login"))

        return render_template("auth/register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            user = User.query.filter_by(email=email).first()
            if user and user.check_password(password):
                login_user(user)
                flash("Welcome back!", "success")
                return redirect(url_for("dashboard"))

            flash("Invalid email or password.", "danger")

        return render_template("auth/login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        flash("Logged out.", "info")
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        enrolled_courses = current_user.courses
        created_courses = current_user.created_courses if current_user.role == "instructor" else []
        return render_template(
            "dashboard.html",
            enrolled_courses=enrolled_courses,
            created_courses=created_courses,
        )

    @app.route("/courses")
    @login_required
    def courses():
        all_courses = Course.query.order_by(Course.created_at.desc()).all()
        return render_template("courses/list.html", courses=all_courses)

    @app.route("/courses/new", methods=["GET", "POST"])
    @login_required
    def create_course():
        if current_user.role != "instructor":
            flash("Only instructors can create courses.", "warning")
            return redirect(url_for("courses"))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            if not title or not description:
                flash("Title and description are required.", "danger")
                return render_template("courses/new.html")

            course = Course(title=title, description=description, instructor_id=current_user.id)
            db.session.add(course)
            db.session.commit()
            flash("Course created successfully.", "success")
            return redirect(url_for("course_detail", course_id=course.id))

        return render_template("courses/new.html")

    @app.route("/courses/<int:course_id>", methods=["GET", "POST"])
    @login_required
    def course_detail(course_id):
        course = Course.query.get_or_404(course_id)

        if request.method == "POST":
            action = request.form.get("action")

            if action == "enroll":
                if current_user not in course.students:
                    course.students.append(current_user)
                    db.session.commit()
                    flash("You are enrolled in this course.", "success")
                return redirect(url_for("course_detail", course_id=course.id))

            if action == "post_discussion":
                content = request.form.get("content", "").strip()
                if content:
                    post = DiscussionPost(content=content, course_id=course.id, author_id=current_user.id)
                    db.session.add(post)
                    db.session.commit()
                    flash("Message posted.", "success")
                else:
                    flash("Message cannot be empty.", "warning")
                return redirect(url_for("course_detail", course_id=course.id))

            if action == "submit_assignment":
                assignment_id = request.form.get("assignment_id")
                content = request.form.get("submission_content", "").strip()
                upload = request.files.get("submission_file")
                has_new_file = bool(upload and upload.filename)
                assignment = Assignment.query.get(int(assignment_id)) if assignment_id else None
                upload_folder = current_app.config["UPLOAD_FOLDER"]

                if not assignment or assignment.course_id != course.id:
                    flash("Invalid assignment.", "danger")
                    return redirect(url_for("course_detail", course_id=course.id))

                if current_user.role != "student":
                    flash("Only students can submit assignments.", "warning")
                    return redirect(url_for("course_detail", course_id=course.id))
                if current_user not in course.students:
                    flash("Enroll in this course to submit work.", "warning")
                    return redirect(url_for("course_detail", course_id=course.id))

                existing = Submission.query.filter_by(
                    assignment_id=assignment.id,
                    student_id=current_user.id,
                ).first()

                will_have_text = bool(content)
                will_have_file = has_new_file or bool(existing and existing.upload_stored_name)
                if not will_have_text and not will_have_file:
                    flash("Add written text and/or attach a file from your device.", "danger")
                    return redirect(url_for("course_detail", course_id=course.id))
                # Backward compatibility: some older DBs may still have submission.content as NOT NULL.
                content_to_store = content if content else ("[File submission]" if will_have_file else None)

                stored_name = None
                original_name = None
                if has_new_file:
                    result = save_upload(upload, upload_folder)
                    if not result:
                        flash(
                            "Could not save that file. Use an allowed type (PDF, images, Office, ZIP, TXT, CSV).",
                            "danger",
                        )
                        return redirect(url_for("course_detail", course_id=course.id))
                    stored_name, original_name = result
                    if existing and existing.upload_stored_name and existing.upload_stored_name != stored_name:
                        delete_stored_file(upload_folder, existing.upload_stored_name)

                if existing:
                    existing.content = content_to_store
                    existing.submitted_at = datetime.utcnow()
                    if has_new_file:
                        existing.upload_stored_name = stored_name
                        existing.upload_original_name = original_name
                    db.session.commit()
                    flash("Submission updated.", "success")
                else:
                    submission = Submission(
                        content=content_to_store,
                        assignment_id=assignment.id,
                        student_id=current_user.id,
                        upload_stored_name=stored_name,
                        upload_original_name=original_name,
                    )
                    db.session.add(submission)
                    db.session.commit()
                    flash("Assignment submitted.", "success")
                return redirect(url_for("course_detail", course_id=course.id))

        assignments = Assignment.query.filter_by(course_id=course.id).order_by(Assignment.created_at.desc()).all()
        quizzes = Quiz.query.filter_by(course_id=course.id).order_by(Quiz.created_at.desc()).all()
        posts = DiscussionPost.query.filter_by(course_id=course.id).order_by(DiscussionPost.created_at.desc()).all()
        user_submissions = {
            s.assignment_id: s
            for s in Submission.query.filter_by(student_id=current_user.id).all()
        }
        submission_counts = {
            a.id: Submission.query.filter_by(assignment_id=a.id).count() for a in assignments
        }
        latest_attempts = {}
        if current_user.role == "student":
            for q in quizzes:
                latest_attempts[q.id] = (
                    QuizAttempt.query.filter_by(quiz_id=q.id, student_id=current_user.id)
                    .order_by(QuizAttempt.started_at.desc())
                    .first()
                )

        return render_template(
            "courses/detail.html",
            course=course,
            assignments=assignments,
            quizzes=quizzes,
            posts=posts,
            user_submissions=user_submissions,
            submission_counts=submission_counts,
            latest_attempts=latest_attempts,
        )

    @app.route("/courses/<int:course_id>/assignments/<int:assignment_id>/submissions")
    @login_required
    def assignment_submissions(course_id, assignment_id):
        course = Course.query.get_or_404(course_id)
        assignment = Assignment.query.get_or_404(assignment_id)
        if assignment.course_id != course.id:
            abort(404)
        if current_user.role != "instructor" or current_user.id != course.instructor_id:
            flash("Only the course instructor can view submissions.", "warning")
            return redirect(url_for("course_detail", course_id=course.id))

        submissions = (
            Submission.query.filter_by(assignment_id=assignment.id)
            .order_by(Submission.submitted_at.desc())
            .all()
        )
        return render_template(
            "courses/assignment_submissions.html",
            course=course,
            assignment=assignment,
            submissions=submissions,
        )

    @app.route("/submissions/<int:submission_id>/download")
    @login_required
    def download_submission_file(submission_id):
        sub = Submission.query.get_or_404(submission_id)
        course = sub.assignment.course
        if sub.student_id != current_user.id and current_user.id != course.instructor_id:
            abort(403)
        if not sub.upload_stored_name:
            abort(404)
        return send_from_directory(
            current_app.config["UPLOAD_FOLDER"],
            sub.upload_stored_name,
            as_attachment=True,
            download_name=sub.upload_original_name or "submission",
        )

    @app.route("/assignments/<int:assignment_id>/resource/download")
    @login_required
    def download_assignment_resource(assignment_id):
        assignment = Assignment.query.get_or_404(assignment_id)
        course = assignment.course
        can_access = (
            current_user.id == course.instructor_id
            or current_user in course.students
        )
        if not can_access:
            abort(403)
        if not assignment.resource_stored_name:
            abort(404)
        return send_from_directory(
            current_app.config["UPLOAD_FOLDER"],
            assignment.resource_stored_name,
            as_attachment=True,
            download_name=assignment.resource_original_name or "assignment-resource",
        )

    @app.route("/courses/<int:course_id>/quizzes/new", methods=["GET", "POST"])
    @login_required
    def create_quiz(course_id):
        course = Course.query.get_or_404(course_id)
        if current_user.role != "instructor" or current_user.id != course.instructor_id:
            flash("Only the course instructor can create quizzes.", "warning")
            return redirect(url_for("course_detail", course_id=course.id))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            if not title:
                flash("Quiz title is required.", "danger")
                return render_template("courses/new_quiz.html", course=course)

            quiz = Quiz(title=title, description=description or None, course_id=course.id)
            db.session.add(quiz)
            db.session.commit()
            flash("Quiz created. Add questions now.", "success")
            return redirect(url_for("edit_quiz", quiz_id=quiz.id))

        return render_template("courses/new_quiz.html", course=course)

    @app.route("/quizzes/<int:quiz_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_quiz(quiz_id):
        quiz = Quiz.query.get_or_404(quiz_id)
        course = quiz.course
        if current_user.role != "instructor" or current_user.id != course.instructor_id:
            flash("Only the course instructor can edit this quiz.", "warning")
            return redirect(url_for("course_detail", course_id=course.id))

        if request.method == "POST":
            action = request.form.get("action")
            if action == "add_question":
                prompt = request.form.get("prompt", "").strip()
                choices = [
                    request.form.get("choice1", "").strip(),
                    request.form.get("choice2", "").strip(),
                    request.form.get("choice3", "").strip(),
                    request.form.get("choice4", "").strip(),
                ]
                correct = request.form.get("correct", "1").strip()

                if not prompt or any(not c for c in choices):
                    flash("Question and all 4 choices are required.", "danger")
                    return redirect(url_for("edit_quiz", quiz_id=quiz.id))

                try:
                    correct_idx = int(correct) - 1
                except ValueError:
                    correct_idx = 0
                correct_idx = max(0, min(3, correct_idx))

                q = QuizQuestion(prompt=prompt, quiz_id=quiz.id)
                db.session.add(q)
                db.session.flush()

                for i, text_val in enumerate(choices):
                    db.session.add(
                        QuizChoice(
                            text=text_val[:255],
                            is_correct=(i == correct_idx),
                            question_id=q.id,
                        )
                    )
                db.session.commit()
                flash("Question added.", "success")
                return redirect(url_for("edit_quiz", quiz_id=quiz.id))

            if action == "delete_question":
                qid = request.form.get("question_id")
                q = QuizQuestion.query.get(int(qid)) if qid else None
                if q and q.quiz_id == quiz.id:
                    db.session.delete(q)
                    db.session.commit()
                    flash("Question deleted.", "info")
                return redirect(url_for("edit_quiz", quiz_id=quiz.id))

        questions = QuizQuestion.query.filter_by(quiz_id=quiz.id).all()
        return render_template("courses/edit_quiz.html", quiz=quiz, course=course, questions=questions)

    @app.route("/quizzes/<int:quiz_id>/take", methods=["GET", "POST"])
    @login_required
    def take_quiz(quiz_id):
        quiz = Quiz.query.get_or_404(quiz_id)
        course = quiz.course

        if current_user.role != "student":
            flash("Only students can take quizzes.", "warning")
            return redirect(url_for("course_detail", course_id=course.id))
        if current_user not in course.students:
            flash("Enroll in this course to take quizzes.", "warning")
            return redirect(url_for("course_detail", course_id=course.id))

        questions = QuizQuestion.query.filter_by(quiz_id=quiz.id).all()
        if not questions:
            flash("This quiz has no questions yet.", "warning")
            return redirect(url_for("course_detail", course_id=course.id))

        if request.method == "POST":
            attempt = QuizAttempt(quiz_id=quiz.id, student_id=current_user.id)
            db.session.add(attempt)
            db.session.flush()

            correct_count = 0
            for q in questions:
                selected = request.form.get(f"q_{q.id}")
                choice = QuizChoice.query.get(int(selected)) if selected else None
                if choice and choice.question_id == q.id:
                    ans = QuizAnswer(attempt_id=attempt.id, question_id=q.id, choice_id=choice.id)
                    db.session.add(ans)
                    if choice.is_correct:
                        correct_count += 1
                else:
                    db.session.add(QuizAnswer(attempt_id=attempt.id, question_id=q.id, choice_id=None))

            total = len(questions)
            score = int(round((correct_count / total) * 100)) if total else 0
            attempt.score = score
            attempt.submitted_at = datetime.utcnow()
            db.session.commit()
            flash(f"Quiz submitted. Score: {score}%", "success")
            return redirect(url_for("quiz_result", attempt_id=attempt.id))

        return render_template("courses/take_quiz.html", quiz=quiz, course=course, questions=questions)

    @app.route("/quiz-attempts/<int:attempt_id>")
    @login_required
    def quiz_result(attempt_id):
        attempt = QuizAttempt.query.get_or_404(attempt_id)
        quiz = attempt.quiz
        course = quiz.course

        if attempt.student_id != current_user.id and current_user.id != course.instructor_id:
            abort(403)

        questions = QuizQuestion.query.filter_by(quiz_id=quiz.id).all()
        answers = {a.question_id: a for a in QuizAnswer.query.filter_by(attempt_id=attempt.id).all()}
        correct_choice_by_q = {}
        for q in questions:
            correct_choice_by_q[q.id] = QuizChoice.query.filter_by(question_id=q.id, is_correct=True).first()

        return render_template(
            "courses/quiz_result.html",
            attempt=attempt,
            quiz=quiz,
            course=course,
            questions=questions,
            answers=answers,
            correct_choice_by_q=correct_choice_by_q,
        )

    @app.route("/courses/<int:course_id>/assignments/new", methods=["GET", "POST"])
    @login_required
    def create_assignment(course_id):
        course = Course.query.get_or_404(course_id)
        if current_user.id != course.instructor_id:
            flash("Only this course instructor can add assignments.", "warning")
            return redirect(url_for("course_detail", course_id=course.id))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            details = request.form.get("details", "").strip()
            due_date_raw = request.form.get("due_date", "").strip()
            resource_file = request.files.get("resource_file")
            has_resource = bool(resource_file and resource_file.filename)

            due_date = None
            if due_date_raw:
                try:
                    due_date = datetime.strptime(due_date_raw, "%Y-%m-%d").date()
                except ValueError:
                    flash("Invalid due date.", "danger")
                    return render_template("courses/new_assignment.html", course=course)

            if not title or not details:
                flash("Title and details are required.", "danger")
                return render_template("courses/new_assignment.html", course=course)

            resource_stored_name = None
            resource_original_name = None
            if has_resource:
                resource_result = save_upload(resource_file, current_app.config["UPLOAD_FOLDER"])
                if not resource_result:
                    flash(
                        "Could not upload attachment. Use PDF, images, Office, ZIP, TXT, or CSV.",
                        "danger",
                    )
                    return render_template("courses/new_assignment.html", course=course)
                resource_stored_name, resource_original_name = resource_result

            assignment = Assignment(
                title=title,
                details=details,
                due_date=due_date,
                course_id=course.id,
                resource_stored_name=resource_stored_name,
                resource_original_name=resource_original_name,
            )
            db.session.add(assignment)
            db.session.commit()
            flash("Assignment added.", "success")
            return redirect(url_for("course_detail", course_id=course.id))

        return render_template("courses/new_assignment.html", course=course)

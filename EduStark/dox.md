# Backend Controller Documentation

This document explains how backend controllers are organized in the EduStark Flask app.

## Where Controllers Live

- Main controller module: `app/routes.py`
- Route registration entrypoint: `register_routes(app)` in `app/routes.py`
- App factory that wires everything: `create_app()` in `app/__init__.py`

The project currently keeps all controllers in one file (`app/routes.py`) and groups behavior by feature.



## 1) Home and Authentication Controllers

### `index`
- **Route**: `GET /`
- **Purpose**: shows landing page and recent courses.

### `register`
- **Route**: `GET/POST /register`
- **Purpose**: creates a user account (student/instructor).
- **Validation**:
  - name/email/password required
  - email uniqueness check
- **DB write**: inserts `User` with password hash.

### `login`
- **Route**: `GET/POST /login`
- **Purpose**: authenticates user and starts session via Flask-Login.

### `logout`
- **Route**: `GET /logout`
- **Purpose**: ends user session.

## 2) Dashboard and Course Catalog Controllers

### `dashboard`
- **Route**: `GET /dashboard`
- **Purpose**:
  - students: see enrolled courses
  - instructors: see created courses

### `courses`
- **Route**: `GET /courses`
- **Purpose**: list all courses.

### `create_course`
- **Route**: `GET/POST /courses/new`
- **Access**: instructor only
- **Purpose**: create a course.

## 3) Course Detail Controller (core multipurpose flow)

### `course_detail`
- **Route**: `GET/POST /courses/<course_id>`
- **Purpose**:
  - display assignments, quizzes, discussion, and student submission status
  - process multiple POST actions from same page

POST `action` handlers inside this controller:

- `enroll`
  - enrolls student to course if not already enrolled.

- `post_discussion`
  - creates `DiscussionPost` for the course.

- `submit_assignment`
  - student submits/updates assignment text and/or file upload
  - validates enrollment and role
  - replaces old uploaded file if a new file is uploaded
  - writes to `Submission`

GET rendering data includes:
- assignments + per-assignment submission counts
- quizzes + latest student attempts
- discussion posts
- map of current student's assignment submissions

## 4) Assignment Controllers

### `create_assignment`
- **Route**: `GET/POST /courses/<course_id>/assignments/new`
- **Access**: only course instructor
- **Purpose**:
  - create assignment with title/details/due date
  - optional instructor attachment upload (resource file)
- **DB write**: inserts `Assignment`.

### `assignment_submissions`
- **Route**: `GET /courses/<course_id>/assignments/<assignment_id>/submissions`
- **Access**: only course instructor
- **Purpose**: instructor view of all student submissions for assignment.

### `download_submission_file`
- **Route**: `GET /submissions/<submission_id>/download`
- **Access**: submission owner student OR course instructor
- **Purpose**: securely download student-uploaded submission file.

### `download_assignment_resource`
- **Route**: `GET /assignments/<assignment_id>/resource/download`
- **Access**: enrolled students OR course instructor
- **Purpose**: securely download instructor assignment attachment.

## 5) Quiz / Assessment Controllers

### `create_quiz`
- **Route**: `GET/POST /courses/<course_id>/quizzes/new`
- **Access**: only course instructor
- **Purpose**: create quiz shell (title/description).

### `edit_quiz`
- **Route**: `GET/POST /quizzes/<quiz_id>/edit`
- **Access**: only course instructor
- **Purpose**:
  - add MCQ questions (4 options + correct option)
  - delete quiz questions

### `take_quiz`
- **Route**: `GET/POST /quizzes/<quiz_id>/take`
- **Access**: enrolled students only
- **Purpose**:
  - render quiz questions
  - create `QuizAttempt`
  - store per-question `QuizAnswer`
  - auto-calculate score percentage

### `quiz_result`
- **Route**: `GET /quiz-attempts/<attempt_id>`
- **Access**: attempt owner student OR course instructor
- **Purpose**: show score and answer review.

## 6) Error Controller

### `handle_file_too_large`
- **Decorator**: `@app.errorhandler(RequestEntityTooLarge)`
- **Purpose**: graceful message when upload exceeds configured max size.

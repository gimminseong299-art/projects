from datetime import date, timedelta
from math import floor

import streamlit as st


WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]
MAX_SUBJECTS = 4


def distribute_hours(total_hours: float, subjects: list[dict[str, int | str]]) -> list[float]:
    """Distribute study time in 15-minute units according to subject weights."""
    total_units = round(total_hours * 4)
    weight_sum = sum(int(subject["weight"]) for subject in subjects)
    exact_units = [total_units * int(subject["weight"]) / weight_sum for subject in subjects]
    allocated_units = [floor(units) for units in exact_units]
    remaining_units = total_units - sum(allocated_units)
    remainder_order = sorted(
        range(len(subjects)),
        key=lambda index: (exact_units[index] - allocated_units[index], -index),
        reverse=True,
    )
    for index in remainder_order[:remaining_units]:
        allocated_units[index] += 1
    return [units / 4 for units in allocated_units]


def build_plan(
    exam_date: date,
    daily_hours: float,
    study_weekdays: list[int],
    subjects: list[dict[str, int | str]],
) -> tuple[list[dict[str, str | float]], list[date]]:
    tasks = []
    study_dates = []
    study_date = date.today()

    while study_date < exam_date:
        if study_date.weekday() in study_weekdays:
            study_dates.append(study_date)
            for subject, hours in zip(subjects, distribute_hours(daily_hours, subjects)):
                if hours > 0:
                    tasks.append(
                        {
                            "id": f"{study_date.isoformat()}:{subject['name']}",
                            "date": study_date.isoformat(),
                            "subject": str(subject["name"]),
                            "hours": hours,
                        }
                    )
        study_date += timedelta(days=1)
    return tasks, study_dates


def sync_task_completion(task_id: str) -> None:
    completed = st.session_state["completed_tasks"]
    checkbox_key = f"task_{task_id}"
    if st.session_state[checkbox_key]:
        completed.add(task_id)
    else:
        completed.discard(task_id)


def format_duration(hours: float) -> str:
    total_minutes = round(hours * 60)
    whole_hours, minutes = divmod(total_minutes, 60)
    parts = []
    if whole_hours:
        parts.append(f"{whole_hours}시간")
    if minutes:
        parts.append(f"{minutes}분")
    return " ".join(parts) or "0분"


st.set_page_config(page_title="나만의 학습 플래너", page_icon="📚", layout="wide")
st.markdown(
    """
    <style>
    .block-container { max-width: 1120px; padding-top: 2rem; }
    [data-testid="stMetric"] {
        background: #f4f7ff;
        border: 1px solid #e6ebf5;
        padding: 1rem 1.2rem;
        border-radius: 14px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("📚 나만의 학습 루틴 플래너")
st.caption("시험 날짜와 하루 공부 시간을 입력하면 과목 비중에 맞춘 주간 계획을 만들어요.")

with st.form("planner_form"):
    st.subheader("학습 목표 설정")
    exam_date = st.date_input("목표 시험일", min_value=date.today() + timedelta(days=1))
    available_hours = st.number_input(
        "하루 가용 학습 시간",
        min_value=0.5,
        max_value=16.0,
        value=3.0,
        step=0.5,
        help="선택한 공부 요일마다 확보할 수 있는 시간입니다.",
    )
    selected_weekdays = st.multiselect(
        "공부할 요일",
        options=list(range(7)),
        default=[0, 1, 2, 3, 4, 5],
        format_func=lambda weekday: f"{WEEKDAYS[weekday]}요일",
    )

    st.markdown("**과목과 중요도** · 중요도는 과목 간 학습 시간의 비율로 사용됩니다.")
    subject_inputs = []
    for index in range(MAX_SUBJECTS):
        name_column, weight_column = st.columns([3, 1])
        with name_column:
            name = st.text_input(
                f"과목 {index + 1}",
                value=["영어", "한국사", "전공 과목", ""][index],
                key=f"subject_name_{index}",
                placeholder="과목명 (비워두면 제외)",
            )
        with weight_column:
            weight = st.number_input(
                "중요도",
                min_value=1,
                max_value=10,
                value=[3, 2, 1, 1][index],
                step=1,
                key=f"subject_weight_{index}",
            )
        if name.strip():
            subject_inputs.append({"name": name.strip(), "weight": int(weight)})

    submitted = st.form_submit_button(
        "내 학습 계획 만들기",
        type="primary",
        use_container_width=True,
    )

if submitted:
    subject_names = [str(subject["name"]).casefold() for subject in subject_inputs]
    if not subject_inputs:
        st.error("과목을 하나 이상 입력해 주세요.")
    elif len(subject_names) != len(set(subject_names)):
        st.error("과목명은 서로 다르게 입력해 주세요.")
    elif not selected_weekdays:
        st.error("공부할 요일을 하나 이상 선택해 주세요.")
    else:
        tasks, study_dates = build_plan(
            exam_date,
            available_hours,
            selected_weekdays,
            subject_inputs,
        )
        if not tasks:
            st.error("시험 전까지 계획할 수 있는 공부 날짜가 없습니다. 시험일이나 공부 요일을 확인해 주세요.")
        else:
            st.session_state["planner_data"] = {
                "exam_date": exam_date,
                "daily_hours": available_hours,
                "subjects": subject_inputs,
                "tasks": tasks,
                "study_dates": [day.isoformat() for day in study_dates],
            }
            st.session_state["completed_tasks"] = set()
            st.session_state["selected_week"] = 0

plan = st.session_state.get("planner_data")
if plan:
    tasks = plan["tasks"]
    completed_tasks = st.session_state.setdefault("completed_tasks", set())
    all_task_ids = {str(task["id"]) for task in tasks}
    completed_tasks.intersection_update(all_task_ids)
    total_tasks = len(tasks)
    completed_count = len(completed_tasks)
    total_hours = sum(float(task["hours"]) for task in tasks)
    completed_hours = sum(
        float(task["hours"])
        for task in tasks
        if str(task["id"]) in completed_tasks
    )
    progress = completed_hours / total_hours if total_hours else 0.0
    days_left = (plan["exam_date"] - date.today()).days

    st.divider()
    st.subheader("내 학습 현황")
    metric_columns = st.columns(3)
    metric_columns[0].metric("시험까지", f"D-{days_left}")
    metric_columns[1].metric("계획된 학습 항목", f"{total_tasks}개")
    metric_columns[2].metric("완료 항목", f"{completed_count} / {total_tasks}")
    st.progress(
        progress,
        text=(
            f"전체 달성률 {progress:.0%} · "
            f"{format_duration(completed_hours)} / {format_duration(total_hours)}"
        ),
    )

    subject_summary = []
    for subject in plan["subjects"]:
        subject_name = str(subject["name"])
        subject_tasks = [
            task for task in tasks if task["subject"] == subject_name
        ]
        subject_total_hours = sum(float(task["hours"]) for task in subject_tasks)
        subject_completed_hours = sum(
            float(task["hours"])
            for task in subject_tasks
            if str(task["id"]) in completed_tasks
        )
        subject_progress = (
            subject_completed_hours / subject_total_hours
            if subject_total_hours
            else 0.0
        )
        subject_summary.append(
            {
                "과목": subject_name,
                "계획 시간": format_duration(subject_total_hours),
                "완료 시간": format_duration(subject_completed_hours),
                "달성률": subject_progress,
            }
        )

    st.subheader("과목별 달성률 요약")
    st.dataframe(
        subject_summary,
        column_config={
            "달성률": st.column_config.ProgressColumn(
                "달성률",
                min_value=0.0,
                max_value=1.0,
                format="percent",
            )
        },
        hide_index=True,
        width="stretch",
    )

    week_starts = sorted(
        {
            date.fromisoformat(day) - timedelta(days=date.fromisoformat(day).weekday())
            for day in plan["study_dates"]
        }
    )
    week_column, _ = st.columns([1, 2])
    with week_column:
        selected_week = st.selectbox(
            "확인할 주차",
            options=list(range(len(week_starts))),
            format_func=lambda index: (
                f"{week_starts[index]:%Y.%m.%d} - "
                f"{week_starts[index] + timedelta(days=6):%m.%d}"
            ),
            key="selected_week",
        )

    week_start = week_starts[selected_week]
    week_end = week_start + timedelta(days=7)
    week_tasks = [
        task
        for task in tasks
        if week_start <= date.fromisoformat(str(task["date"])) < week_end
    ]
    schedule_rows = []
    for day in sorted({str(task["date"]) for task in week_tasks}):
        day_tasks = [task for task in week_tasks if task["date"] == day]
        schedule_rows.append(
            {
                "날짜": date.fromisoformat(day).strftime("%m월 %d일"),
                "요일": f"{WEEKDAYS[date.fromisoformat(day).weekday()]}요일",
                "학습 과목": " · ".join(
                    f"{task['subject']} {format_duration(float(task['hours']))}"
                    for task in day_tasks
                ),
                "총 학습 시간": format_duration(
                    sum(float(task["hours"]) for task in day_tasks)
                ),
            }
        )

    st.subheader("주간 시간표")
    st.dataframe(schedule_rows, hide_index=True, width="stretch")

    chart_rows = []
    for day in sorted({str(task["date"]) for task in week_tasks}):
        day_tasks = [task for task in week_tasks if task["date"] == day]
        planned_hours = sum(float(task["hours"]) for task in day_tasks)
        completed_hours = sum(
            float(task["hours"])
            for task in day_tasks
            if str(task["id"]) in completed_tasks
        )
        chart_rows.append(
            {
                "날짜": date.fromisoformat(day).strftime("%m월 %d일"),
                "계획 시간": planned_hours,
                "완료 시간": completed_hours,
            }
        )

    st.subheader("일별 계획·완료 학습 시간")
    st.caption("체크리스트에서 완료한 항목의 공부 시간을 완료 시간으로 집계합니다.")
    st.bar_chart(
        chart_rows,
        x="날짜",
        y=["계획 시간", "완료 시간"],
        y_label="시간",
        sort=False,
        stack=False,
    )

    st.subheader("학습 체크리스트")
    scope_column, incomplete_column = st.columns([1, 1])
    with scope_column:
        checklist_scope = st.radio(
            "표시 범위",
            options=["이번 주", "오늘"],
            horizontal=True,
            key="checklist_scope",
        )
    with incomplete_column:
        incomplete_only = st.checkbox("미완료 항목만 보기", key="incomplete_only")

    checklist_tasks = (
        [
            task
            for task in tasks
            if task["date"] == date.today().isoformat()
        ]
        if checklist_scope == "오늘"
        else week_tasks
    )
    if incomplete_only:
        checklist_tasks = [
            task for task in checklist_tasks if str(task["id"]) not in completed_tasks
        ]

    if not checklist_tasks:
        st.info(
            "조건에 맞는 미완료 학습 항목이 없습니다."
            if incomplete_only
            else "오늘 예정된 학습 항목이 없습니다."
        )

    for task in checklist_tasks:
        task_id = str(task["id"])
        checkbox_key = f"task_{task_id}"
        st.checkbox(
            f"{task['date']} · {task['subject']} · "
            f"{format_duration(float(task['hours']))}",
            value=task_id in completed_tasks,
            key=checkbox_key,
            on_change=sync_task_completion,
            args=(task_id,),
        )
else:
    st.info("목표를 입력하고 계획을 만들면 주차별 시간표와 진도 체크리스트가 여기에 표시됩니다.")
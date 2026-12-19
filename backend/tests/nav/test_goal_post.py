"""An open app alone must not end a guide that still has steps left."""
from app.agent.schemas import PostconditionAnyOfLabels, PostconditionPackage
from app.nav.goal_post import goal_post_for

APP_OPEN = PostconditionPackage(package="com.android.settings")


def test_open_app_is_not_the_goal_of_a_longer_plan() -> None:
    assert goal_post_for(APP_OPEN, step_count=3) is None


def test_open_app_is_the_goal_of_a_one_step_plan() -> None:
    assert goal_post_for(APP_OPEN, step_count=1) == APP_OPEN


def test_labels_on_the_final_screen_stay_the_goal() -> None:
    labels = PostconditionAnyOfLabels(any_of_labels=["Use Wi-Fi"], package="com.android.settings")
    assert goal_post_for(labels, step_count=3) == labels

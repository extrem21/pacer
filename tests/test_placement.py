from lemon.model import Job, Machine
from lemon.placement import NormalPlacement, SwapConfig, SwapPlacement

SIGMAS = {"steady": 0.05, "steadier": 0.04, "erratic": 0.4}
IDLE = {i: Machine(i, "gen1") for i in (3, 1, 2)}  # 3 has been idle longest


def queue(*kinds: str, start: int = 0) -> dict[int, Job]:
    return {i: Job(i, kind, 0.0, 10.0) for i, kind in enumerate(kinds, start)}


def swap(scores: dict[int, float], lookahead: int = 100) -> SwapPlacement:
    return SwapPlacement(
        lambda m: scores.get(m, 0.0),
        lambda job_type, hardware: SIGMAS.get(job_type),
        SwapConfig(lookahead=lookahead),
    )


def pick(policy: SwapPlacement | NormalPlacement, **waiting: dict[int, Job]) -> object:
    p = policy.choose(IDLE, waiting.get("urgent", {}), waiting["normal"])
    return p and (p.job_id, p.machine_id)


def test_normal_placement_is_urgent_first_then_oldest_on_the_longest_idle() -> None:
    assert pick(NormalPlacement(), normal=queue("erratic", "steady")) == (0, 3)
    urgent = queue("erratic", start=9)
    assert pick(NormalPlacement(), normal=queue("steady"), urgent=urgent) == (9, 3)


def test_without_suspects_swapping_changes_nothing() -> None:
    normal = queue("erratic", "steady")
    assert pick(swap({1: 1.0}), normal=normal) == pick(NormalPlacement(), normal=normal)


def test_the_worst_suspect_gets_the_steadiest_job() -> None:
    normal = queue("erratic", "steady", "steadier", "steadier")
    assert pick(swap({1: 2.0, 2: 5.0}), normal=normal) == (2, 2)


def test_urgent_jobs_never_go_to_suspects() -> None:
    everyone = {1: 2.0, 2: 2.0, 3: 2.0}
    urgent = queue("steady", start=9)
    assert pick(swap(everyone), normal={}, urgent=urgent) is None
    assert pick(swap({3: 2.0}), normal={}, urgent=urgent) == (9, 1)


def test_with_no_predictable_job_a_trusted_machine_is_preferred() -> None:
    policy = swap({3: 2.0})
    assert pick(policy, normal=queue("erratic")) == (0, 1)
    assert policy.shortfalls == 0


def test_a_lone_suspect_still_works_and_the_shortfall_is_counted() -> None:
    policy = swap({1: 2.0, 2: 3.0, 3: 2.0})
    assert pick(policy, normal=queue("erratic", "unknown type")) == (0, 3)
    assert policy.shortfalls == 1


def test_a_suspect_looks_only_so_far_back() -> None:
    normal = queue("erratic", "erratic", "steady")
    assert pick(swap({3: 2.0}, lookahead=2), normal=normal) == (0, 1)
    assert pick(swap({3: 2.0}, lookahead=3), normal=normal) == (2, 3)

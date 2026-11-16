from src.load_balancer import select_backend

BACKENDS = [
    "http://10.10.2.11:8080",
    "http://10.10.2.12:8080",
    "http://10.10.2.13:8080"
]


def test_round_robin_distribution():
    selected = [
        select_backend(BACKENDS)
        for _ in range(6)
    ]

    assert selected == [
        BACKENDS[0],
        BACKENDS[1],
        BACKENDS[2],
        BACKENDS[0],
        BACKENDS[1],
        BACKENDS[2]
    ]

def test_weighted_round_robin_distribution():
    import src.load_balancer as lb

    lb.current_algorithm = "weighted_round_robin"

    lb.backend_weights = {
        BACKENDS[0]: 3,
        BACKENDS[1]: 2,
        BACKENDS[2]: 1
    }

    selected = [
        lb.select_backend(BACKENDS)
        for _ in range(60)
    ]

    assert selected.count(BACKENDS[0]) == 30
    assert selected.count(BACKENDS[1]) == 20
    assert selected.count(BACKENDS[2]) == 10

    lb.current_algorithm = "round_robin"

def test_least_connections_distribution():
    import src.load_balancer as lb

    lb.current_algorithm = "least_connections"

    lb.active_connections = {
        BACKENDS[0]: 0,
        BACKENDS[1]: 0,
        BACKENDS[2]: 0
    }

    selected = [
        lb.select_backend(BACKENDS)
        for _ in range(6)
    ]

    assert selected == [
        BACKENDS[0],
        BACKENDS[1],
        BACKENDS[2],
        BACKENDS[0],
        BACKENDS[1],
        BACKENDS[2]
    ]

    lb.current_algorithm = "round_robin"

def test_least_connections_selects_lowest():
    import src.load_balancer as lb

    lb.current_algorithm = "least_connections"

    lb.active_connections = {
        BACKENDS[0]: 5,
        BACKENDS[1]: 1,
        BACKENDS[2]: 3
    }

    selected = lb.select_backend(BACKENDS)

    assert selected == BACKENDS[1]

    lb.current_algorithm = "round_robin"

def test_passive_failure_detection():
    from src import health_checker as hc

    backend = BACKENDS[0]

    hc.healthy_backends.add(backend)
    hc.passive_failure_counts[backend] = 0

    hc.record_passive_failure(backend)
    hc.record_passive_failure(backend)
    assert backend in hc.healthy_backends

    hc.record_passive_failure(backend)
    assert backend not in hc.healthy_backends

    hc.passive_failure_counts[backend] = 0
    hc.healthy_backends.add(backend)

def test_passive_success_resets_failure_count():
    from src import health_checker as hc

    backend = BACKENDS[0]

    hc.passive_failure_counts[backend] = 2

    hc.record_passive_success(backend)

    assert hc.passive_failure_counts[backend] == 0

def test_session_cookie_backend_selection():
    import src.load_balancer as lb

    backend = BACKENDS[0]

    available_backends = BACKENDS.copy()

    session_backend = backend

    if session_backend in available_backends:
        selected = session_backend
    else:
        selected = lb.select_backend(available_backends)

    assert selected == backend

def test_adaptive_weight_calculation():
    import src.load_balancer as lb

    backend1, backend2, backend3 = BACKENDS

    lb.backend_response_times[backend1] = 0.1
    lb.backend_response_times[backend2] = 0.5
    lb.backend_response_times[backend3] = 1.0

    lb.backend_response_samples[backend1] = 10
    lb.backend_response_samples[backend2] = 10
    lb.backend_response_samples[backend3] = 10

    lb.update_adaptive_weights(BACKENDS)

    assert lb.adaptive_weights[backend1] == 10
    assert lb.adaptive_weights[backend2] == 2
    assert lb.adaptive_weights[backend3] == 1
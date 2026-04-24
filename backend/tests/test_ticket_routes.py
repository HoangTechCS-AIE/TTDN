from app.routers import tickets as tickets_router


def test_submit_ticket_route_accepts_both_trailing_slash_variants():
    post_paths = {
        route.path
        for route in tickets_router.router.routes
        if "POST" in route.methods
    }

    assert "/api/tickets" in post_paths
    assert "/api/tickets/" in post_paths

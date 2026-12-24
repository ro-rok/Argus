from app.agent.investigation import nodes


def test_log_searches_are_shortened_in_the_prompt_and_say_so():
    lines = [f"INFO line-{i}" for i in range(50)]
    evidence = [{"tool": "search_logs", "args": {}, "result": {"match_count": 50, "log_lines": lines}}]

    text = nodes.format_evidence(evidence)

    assert "line-7" in text and "line-8" not in text
    assert '"log_lines_not_shown": 42' in text and '"match_count": 50' in text
    assert len(evidence[0]["result"]["log_lines"]) == 50  # the record stays whole

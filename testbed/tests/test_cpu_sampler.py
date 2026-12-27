from common.observability import CgroupCpuSampler


def test_utilization_is_usage_over_the_limit_since_the_last_read(tmp_path):
    (tmp_path / "cpu.max").write_text("50000 100000\n")
    (tmp_path / "cpu.stat").write_text("usage_usec 1000000\nuser_usec 1\n")
    times = iter([10.0, 15.0])
    sampler = CgroupCpuSampler(root=str(tmp_path), clock=lambda: next(times))
    assert sampler.sample() is None
    (tmp_path / "cpu.stat").write_text("usage_usec 3000000\n")
    # 2 CPU-seconds in 5 seconds with half a CPU allowed.
    assert sampler.sample() == 80.0


def test_no_cgroup_means_no_value(tmp_path):
    assert CgroupCpuSampler(root=str(tmp_path)).sample() is None

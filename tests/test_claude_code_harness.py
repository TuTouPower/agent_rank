from agent_rank.models import GridCell
from agent_rank.harness.claude_code import (
    ClaudeCodeHarness,
    build_claude_code_cmd,
)
from agent_rank.harness import get_harness
from agent_rank.metrics import parse_claude_code_error, parse_claude_code_metrics


def _cell():
    return GridCell(
        scenario="200k",
        model="claude-opus-5.5",
        effort="high",
        source="claude-code",
        harness="claude-code",
        alias="opus",
    )


def test_claude_code_cmd_builder():
    """AC-001: ClaudeCodeHarness 组装 claude -p 命令，禁工具并传递 effort 与切片"""
    cell = _cell()
    prompt = "分析分层架构"
    fixture = "DJANGO_200K_MOCK_CONTENT" * 10
    cmd = build_claude_code_cmd(cell, f"{prompt}\n\n{fixture}", bin_name="claude")

    assert cmd[0] == "claude"
    assert "-p" in cmd
    assert "--output-format" in cmd and "stream-json" in cmd
    assert "--include-partial-messages" in cmd
    assert cmd[cmd.index("--tools") + 1] == ""
    assert cmd[cmd.index("--model") + 1] == "opus"
    assert cmd[cmd.index("--effort") + 1] == "high"
    assert prompt in cmd[-1] and fixture in cmd[-1]


def test_parse_claude_code_metrics():
    """AC-002: 解析 TTFT、生成窗口与包含缓存的全量输入 token"""
    lines = [
        (0.2, '{"type":"system","subtype":"init"}'),
        (1.4, '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"thinking_delta","thinking":"先想"}}}'),
        (2.0, '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"答案"}}}'),
        (3.0, '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"signature_delta","signature":"x"}}}'),
        (8.0, '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"结束"}}}'),
        (8.2, '{"type":"result","is_error":false,"terminal_reason":"success",'
              '"usage":{"input_tokens":2,"cache_creation_input_tokens":4747,'
              '"cache_read_input_tokens":196000,"output_tokens":850}}'),
    ]

    ttft, decode_window, source, in_toks, out_toks, used_tools = parse_claude_code_metrics(lines)

    assert ttft == 1.4
    assert decode_window == 6.6
    assert source == "claude-code:last_delta_minus_ttft"
    assert in_toks == 200749
    assert out_toks == 850
    assert not used_tools
    assert parse_claude_code_error(lines) is None


def test_parse_claude_code_metrics_detects_tools():
    lines = [
        (0.5, '{"type":"stream_event","event":{"type":"content_block_start",'
              '"content_block":{"type":"tool_use","id":"t1","name":"Bash"}}}'),
    ]

    _, _, _, _, _, used_tools = parse_claude_code_metrics(lines)

    assert used_tools


def test_parse_claude_code_error():
    """AC-003: 模型不可用等 API 错误如实标记为失败"""
    lines = [
        (0.5, '{"type":"result","is_error":true,"terminal_reason":"api_error",'
              '"result":"There is an issue with the selected model"}'),
    ]

    assert parse_claude_code_error(lines) == "There is an issue with the selected model"


def test_harness_registry_claude_code():
    """AC-004: get_harness 支持 claude-code 与 claude 别名"""
    assert isinstance(get_harness("claude-code"), ClaudeCodeHarness)
    assert isinstance(get_harness("claude"), ClaudeCodeHarness)


def test_config_contains_claude_code_cell():
    """AC-005: 主配置包含 claude-opus-5.5 的 Claude Code 格子"""
    from agent_rank.config import load_benchmark_config

    cfg = load_benchmark_config()
    cells = [c for c in cfg.cells if c.harness == "claude-code"]

    assert len(cells) == 1
    cell = cells[0]
    assert cell.model == "claude-opus-5.5"
    assert cell.resolved_cli_model == "opus"
    assert cell.effort == "high"
    assert cell.queue == "claude-code"
    assert cell.scenario == "200k"

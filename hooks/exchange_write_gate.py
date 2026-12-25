#!/usr/bin/env python3
"""Claude Code PreToolUse gate for Hyperliquid exchange writes. Stdlib only.

The ticket protocol (Risk PASS, approval by ticket id, one bounded send) is the
desk's control. This hook adds a mechanical second check in Claude Code: a Bash
command that looks like a signed `/exchange` request gets an "ask" decision, so
the user confirms it even in an auto-accepting session. Anything else gets no
opinion and follows the normal permission flow. The hook never approves.

Standing mandate. When the user has written a valid standing mandate in
`desk.md` (docs/STANDING_MANDATE.md), the hook stays silent instead of asking,
but only when every one of these holds; otherwise it asks as before:

- `HYPERGROK_DESK_ROOT` in the hook's environment names the desk directory, and
  `scripts/standing_mandate.py` reports the mandate in force for the network and
  account of this write;
- every write found is an order, cancel, modify or leverage call; transfers,
  withdrawals, agent approvals, trailing stops, TWAPs, outcome actions, raw
  `/exchange` posts, raw signing helpers, raw action objects, `getattr` calls
  and unscanned scripts always ask, and so does an order that carries a
  priority-fee grouping, a builder fee or a HIP-4 outcome asset;
- the scanned text names exactly one network (testnet or mainnet endpoint or
  SDK constant, comment lines ignored) and it matches the mandate;
- the scanned text names the mandate's account and no other 0x address;
- every `Exchange(...)`, `HttpTransport(...)` or `WebSocketTransport(...)`
  construction names its network explicitly, since the SDKs default to
  mainnet, and no leverage call sets isolated margin;
- the command names one ticket id whose proposal file's last
  `RISK | ... | PASS|REJECT` line is PASS and which holds the line
  `authority: standing mandate <written> sha <fingerprint>` for the mandate as
  it reads now, so a ticket checked against an edited mandate asks.

Silence is not approval: Claude Code's own permission rules still apply. The
hook cannot check sizing, open risk, the daily loss figure or the stop; those
stay with the Risk PASS and the desk's prose rules.

It also asks before a Write or Edit to a file named `desk.md` that adds or
changes a mandate block, and before a Bash command that names `desk.md` with a
redirect, `tee`, in-place edit, move, copy or delete. Removing or revoking a
mandate does not ask.

It reads the command text and any script file the command names. Relative paths
are resolved from the session working directory and from each literal ``cd`` in
the command. A variable in a path is filled in from the environment, or from an
assignment in the same command. Shell scripts are included. A named script that exists but is too
large or unreadable to scan is treated as a write, so a skipped file cannot
slip past. The decision text redacts a 32-byte hex key and never includes the
command or file body.

It does not follow imports, expand globs, or resolve a path that holds a command
substitution or a variable set elsewhere, for example in an earlier command. A
write hidden in a helper module or behind such a path is not seen. Treat it as a
backstop, not as the approval.
"""
import json
import os
import re
import sys

# Signed actions from the Python SDK `Exchange` class and the TypeScript
# `ExchangeClient`: orders, transfers, margin modes, nonces and account changes.
WRITE_METHODS = (
    "order", "bulk_orders", "market_open", "market_close", "cancel", "bulk_cancel",
    "cancel_by_cloid", "bulk_cancel_by_cloid", "modify_order", "bulk_modify_orders_new",
    "update_leverage", "update_isolated_margin", "schedule_cancel", "usd_transfer",
    "spot_transfer", "usd_class_transfer", "sub_account_transfer", "vault_usd_transfer",
    "withdraw_from_bridge", "approve_agent", "approve_builder_fee", "send_asset",
    "sub_account_spot_transfer", "token_delegate", "create_sub_account", "user_set_abstraction",
    "agent_set_abstraction", "user_dex_abstraction", "agent_enable_dex_abstraction",
    "convert_to_multi_sig_user", "multi_sig", "use_big_blocks", "set_referrer", "noop",
    "batchModify", "cancelByCloid", "modify", "scheduleCancel", "twapOrder", "twapCancel",
    "updateLeverage", "updateIsolatedMargin", "usdSend", "spotSend", "withdraw3",
    "usdClassTransfer", "subAccountTransfer", "vaultTransfer", "approveAgent",
    "approveBuilderFee", "sendAsset", "agentSendAsset", "subAccountSpotTransfer", "tokenDelegate",
    "createSubAccount", "userSetAbstraction", "agentSetAbstraction", "userDexAbstraction",
    "agentEnableDexAbstraction", "topUpIsolatedOnlyMargin", "reserveRequestWeight", "cDeposit", "cDeposit2",
    "cWithdraw", "borrowLend", "sendToEvmWithData", "userPortfolioMargin", "convertToMultiSigUser",
    "setReferrer", "userOutcome", "claimRewards", "createVault", "vaultDistribute", "vaultModify",
    "subAccountModify", "hip3LiquidatorTransfer", "trailingStop", "gossipPriorityBid", "gossip_priority_bid",
    "activateOutcomeDeployer", "outcomeDeploy", "authorizeAqav2Role", "validatorL1Stream", "cSignerAction",
    "cValidatorAction", "evmUserModify", "finalizeEvmContract", "linkStakingUser", "perpDeploy", "spotDeploy",
    "spotUser", "registerReferrer", "setDisplayName", "stakingLinkDisableTradingUser", "multiSig",
    "perp_deploy_register_asset", "perp_deploy_set_oracle", "spot_deploy_enable_freeze_privilege",
    "spot_deploy_enable_quote_token", "spot_deploy_freeze_user", "spot_deploy_genesis",
    "spot_deploy_register_hyperliquidity", "spot_deploy_register_spot", "spot_deploy_register_token",
    "spot_deploy_revoke_freeze_privilege", "spot_deploy_set_deployer_trading_fee_share",
    "spot_deploy_token_action_inner", "spot_deploy_user_genesis", "c_signer_inner", "c_signer_jail_self",
    "c_signer_unjail_self", "c_validator_change_profile", "c_validator_register", "c_validator_unregister",
)
# Every documented /exchange action type, plus the ones the SDKs send. A literal
# action object with one of these as its `type`, or a WebSocket post of type
# `action`, is a raw signed action even when no SDK method or URL is in sight.
ACTION_TYPES = (
    "order", "cancel", "cancelByCloid", "scheduleCancel", "modify", "batchModify", "updateLeverage",
    "updateIsolatedMargin", "topUpIsolatedOnlyMargin", "twapOrder", "twapCancel", "trailingStop", "noop",
    "reserveRequestWeight", "userOutcome", "usdSend", "spotSend", "sendAsset", "agentSendAsset",
    "sendToEvmWithData", "withdraw3", "usdClassTransfer", "cDeposit", "cDeposit2", "cWithdraw", "tokenDelegate",
    "vaultTransfer", "hip3LiquidatorTransfer", "approveAgent", "approveBuilderFee", "userDexAbstraction",
    "agentEnableDexAbstraction", "userSetAbstraction", "agentSetAbstraction", "validatorL1Stream",
    "authorizeAqav2Role", "claimRewards", "gossipPriorityBid", "subAccountTransfer", "subAccountSpotTransfer",
    "createSubAccount", "subAccountModify", "borrowLend", "userPortfolioMargin", "multiSig",
    "convertToMultiSigUser", "setReferrer", "registerReferrer", "createVault", "vaultModify", "vaultDistribute",
    "perpDeploy", "spotDeploy", "outcomeDeploy", "activateOutcomeDeployer", "CSignerAction", "CValidatorAction",
    "evmUserModify", "setDisplayName", "linkStakingUser", "stakingLinkDisableTradingUser", "finalizeEvmContract",
    "spotUser", "action",
)
_METHODS = "|".join(WRITE_METHODS)
# The receiver has to look like an exchange client. Matching every `.order` call
# would ask on unrelated code; `ex` and `hl` are the short names that otherwise
# miss the `exch` requirement. `getattr` is matched separately. Text that builds
# or imports an exchange client is the exception: there the receiver can have
# any name (the TypeScript SDK's own examples call theirs `client`), so every
# write method asks.
SDK_WRITE_RE = re.compile(
    r"\b(?:\w*exch\w*|ex|hl)\s*[?!]?\.\s*(" + _METHODS + r")\b\s*(?:[(,)\n;]|$)",
    re.IGNORECASE,
)
EXCHANGE_CLIENT_RE = re.compile(r"\bExchange(?:Client)?\s*\(|\bimport\b(?:[^\n;]*|\s*[({][^)}]*)\bExchange(?:Client)?\b")
ANY_RECEIVER_WRITE_RE = re.compile(r"(?:\.\s*|\[\s*[\"'`])(" + _METHODS + r")\b(?:[\"'`]\s*\])?\s*(?:[(,)]|$)", re.IGNORECASE | re.MULTILINE)
GETATTR_WRITE_RE = re.compile(
    r"""getattr\s*\(\s*(?:[\w.]+\s*,\s*["'](""" + _METHODS + r""")["']|[\w.]*exch\w*\s*,\s*(?!["']))""",
    re.IGNORECASE,
)
# A raw POST: the API host's /exchange path, or a base URL joined to it by a
# template, a shell variable, string concatenation or a call argument.
# Hosts are case-insensitive, so `API.HYPERLIQUID.XYZ` is the same exchange.
# Built from pieces so this file's own source is not itself an /exchange match.
ENDPOINT_RE = re.compile(
    r"\.xyz(?::\d+)?" + r"/exchange\b|" + r"\}" + r"/exchange\b|" + r"\$\{?\w+\}?[\"']*" + r"/exchange\b|"
    + r"[+(,=:]\s*[\"'`]" + r"/exchange[\"'`]|%s" + r"/exchange\b|urljoin\([^)\n]*[\"']/?" + r"exchange[\"']|"
    + r"[\"'`]@nktkas/hyperliquid/(?:esm/|script/)?api/" + r"exchange(?:/|[\"'`])",
    re.IGNORECASE,
)
# Signing an action by hand, or posting one through the SDKs' private or
# transport-level senders, is a raw write whatever the action is.
RAW_SIGN_RE = re.compile(
    r"\b(?:sign_l1_action|sign_user_signed_action|sign_multi_sig_\w+|sign_\w+_action|sign_agent|"
    r"sign_approve_builder_fee|signL1Action|signL1Inner|signUserSignedAction|signUserSignedInner|"
    r"signMultiSig\w*|_post_action)\s*\(|\.\s*request\s*\(\s*[\"'`]exchange[\"'`]"
)
RAW_ACTION_RE = re.compile(
    r"""\btype\\?["']?\s*:\s*\\?["'`](""" + "|".join(ACTION_TYPES) + r""")\\?["'`]"""
)
# Order options a standing mandate never covers: a priority-fee grouping object
# (`{"p": rate}`), a builder fee, and a HIP-4 outcome asset (id base 100000000
# or a `#<encoding>` coin).
ORDER_OPTION_RE = re.compile(
    r"""\bgrouping["']?\s*[=:]\s*\{|\bbuilder["']?\s*[=:]\s*(?!None\b|null\b|undefined\b)[^\s,)]|"""
    r"""\b100_?000_?000\b|["'`]#\d+["'`]"""
)
_SCRIPT_EXT = r"py|ts|mts|cts|js|mjs|cjs|sh|bash|zsh"
QUOTED_SCRIPT_RE = re.compile(rf"""["']([^"'\n]+\.(?:{_SCRIPT_EXT}))["']""", re.IGNORECASE)
BARE_SCRIPT_RE = re.compile(rf"""(?<![\w./~\\-])((?:[\w./~-]|\\[^\w\n])+\.(?:{_SCRIPT_EXT}))\b""", re.IGNORECASE)
CD_RE = re.compile(
    r"""(?:^|&&|\|\||[;\n({"'])\s*(?:cd|(?i:set-location|push-location))\s+("[^"\n]+"|'[^'\n]+'|~?[^\s;&|)"']+)"""
)
ASSIGN_RE = re.compile(r"""(?:^|[\s;&|(])(?:\$(?:env:)?)?([A-Za-z_]\w*)\s*=\s*("[^"\n]*"|'[^'\n]*'|[^\s;&|)"']+)""", re.IGNORECASE)
# $NAME, ${NAME}, ${NAME:-default}, ${NAME:?message}, and PowerShell's $env:NAME and ${env:NAME}.
VARIABLE_RE = re.compile(r"\$(?:env:)?([A-Za-z_]\w*)|\$\{(?:env:)?([A-Za-z_]\w*)(?::?(?:-([^}$\n]*)|\?[^}$\n]*))?\}", re.IGNORECASE)
# One shell word, and its parts: "$DESK"/tickets/send.py is a quoted part and a bare one.
WORD_RE = re.compile(r"""((?:\$(?:env:)?)?[A-Za-z_]\w*=)?((?:\\.|"(?:\\.|[^"\\\n])*"|'[^'\n]*'|[^\s"'\\;&|()])+)""", re.IGNORECASE)
WORD_PART_RE = re.compile(r"""\\([^\w./\\])|"((?:\\.|[^"\\\n])*)"|'([^'\n]*)'""")
KEY_RE = re.compile(r"(?:0[xX])?[0-9a-fA-F]{41,}")
# Writes a standing mandate may cover. Everything else in WRITE_METHODS asks.
MANDATE_METHODS = {name.lower() for name in (
    "order", "bulk_orders", "market_open", "market_close", "cancel", "bulk_cancel",
    "cancel_by_cloid", "bulk_cancel_by_cloid", "modify_order", "bulk_modify_orders_new",
    "update_leverage", "batchModify", "cancelByCloid", "modify", "updateLeverage",
)}
TESTNET_RE = re.compile(r"hyperliquid-testnet\.xyz|TESTNET_API_URL|isTestnet\s*:\s*true", re.IGNORECASE)
MAINNET_RE = re.compile(r"api\.hyperliquid\.xyz|MAINNET_API_URL|isTestnet\s*:\s*false", re.IGNORECASE)
ADDRESS_RE = re.compile(r"(?<![0-9a-fA-F])0x[0-9a-fA-F]{40}(?![0-9a-fA-F])")
RISK_VERDICT_RE = re.compile(r"^\s*RISK\b[^\n]*?\|\s*(PASS|REJECT)\s*(?:\||$)", re.MULTILINE)
CONSTRUCTOR_RE = re.compile(r"\b(Exchange|HttpTransport|WebSocketTransport)\s*\(")
LEVERAGE_CALL_RE = re.compile(r"\b(?:update_leverage|updateLeverage)\s*\(")
TICKET_RE = re.compile(r"\b(HG-\d{8}-\d{2})(?:-[A-Z]+)?\b")
# The record's name is matched without case: macOS and Windows file systems open
# `Desk.md` and `DESK.MD` as the same file.
DESK_RECORD_WRITE_RE = re.compile(
    r">>?\|?\s*(?:\"[^\"\n]*|'[^'\n]*|(?:\\.|[^\s&|;'\"\\])*)(?i:desk\.md)|\btee\b|"
    r"\bg?sed\b[^|;&\n]*\s(?:-[a-zA-Z]*i|--in-place)|\bperl\b[^|;&\n]*\s-[a-zA-Z0-9]*i|"
    r"\b(?i:(?:set|add|clear)-content|out-file|(?:copy|move|remove|rename|new)-item)\b|"
    r"\b(?:mv|cp|rm|truncate|ln|dd|install|rsync)\s|open\s*\(|write_text|writeFile|appendFile|os\.replace|os\.rename|shutil\."
)
SHELL_TOOLS = ("Bash", "PowerShell")
EDIT_TOOLS = ("Write", "Edit", "MultiEdit")
MAX_SCRIPT_BYTES = 2_000_000
MAX_SCRIPTS = 32


class Unscanned(Exception):
    def __init__(self, token):
        self.token = token


def redact(text):
    return KEY_RE.sub("0x[redacted]", text)


def _sdk_writes(text):
    pattern = ANY_RECEIVER_WRITE_RE if EXCHANGE_CLIENT_RE.search(text) else SDK_WRITE_RE
    return pattern.finditer(text)


def find_write(text):
    match = next(_sdk_writes(text), None) or GETATTR_WRITE_RE.search(text)
    if match:
        return match.group(1) or "a computed exchange method"
    if ENDPOINT_RE.search(text):
        return "a POST to /exchange"
    if RAW_SIGN_RE.search(text):
        return "a raw signed action"
    action = RAW_ACTION_RE.search(text)
    if action:
        return f"a raw {action.group(1)} action"
    return None


def all_writes(text):
    """Every write in the text: (SDK method names, any write a mandate cannot cover)."""
    methods = {match.group(1).lower() for match in _sdk_writes(text)}
    uncoverable = bool(GETATTR_WRITE_RE.search(text) or ENDPOINT_RE.search(text)
                       or RAW_SIGN_RE.search(text) or RAW_ACTION_RE.search(text))
    return methods, uncoverable


def _code_lines(text):
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("#", "//")))


def _load_mandate_module():
    scripts = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import standing_mandate  # noqa: E402  (stdlib-only module shipped beside the hook)
    return standing_mandate


def _call_arguments(code, start):
    """The argument text of a call whose opening parenthesis is at `start` (bounded scan)."""
    depth = 0
    for index in range(start, min(len(code), start + 2000)):
        if code[index] == "(":
            depth += 1
        elif code[index] == ")":
            depth -= 1
            if depth == 0:
                return code[start + 1:index]
    return None


def construction_refusal(code):
    """Every Exchange or transport construction must name its network explicitly.

    The Python SDK's `Exchange` and the TypeScript transports default to mainnet,
    so a script that names the testnet only for its `Info` client would
    otherwise pass as a testnet write.
    """
    constructions = list(CONSTRUCTOR_RE.finditer(code))
    if not constructions:
        return "the scanned code does not construct its Exchange client or transport, so its network cannot be confirmed"
    for match in constructions:
        arguments = _call_arguments(code, match.end() - 1)
        if arguments is None or not (TESTNET_RE.search(arguments) or MAINNET_RE.search(arguments)):
            return f"a {match.group(1)}(...) construction does not name its network URL or isTestnet flag explicitly"
    return None


def margin_mode_refusal(code):
    for match in LEVERAGE_CALL_RE.finditer(code):
        arguments = _call_arguments(code, match.end() - 1)
        if arguments is None or re.search(r"\bFalse\b|isCross\s*:\s*false", arguments):
            return "a leverage call that sets isolated margin (or cannot be read) changes margin mode and needs your approval"
    return None


def order_option_refusal(code):
    if ORDER_OPTION_RE.search(code):
        return "an order with a priority-fee grouping, a builder fee or an outcome asset is outside any standing mandate"
    return None


def mandate_refusal(command, texts, uncoverable, methods):
    """None when a valid standing mandate covers this write; otherwise the reason it does not."""
    desk_root = os.environ.get("HYPERGROK_DESK_ROOT")
    if not desk_root:
        return "no standing mandate checked: HYPERGROK_DESK_ROOT is not set"
    if uncoverable:
        return ("a raw /exchange post, raw signed action, getattr call or unscanned script "
                "cannot be checked against a standing mandate")
    outside = sorted(methods - MANDATE_METHODS)
    if outside:
        return f"{outside[0]}() is outside any standing mandate and always needs your approval"
    try:
        module = _load_mandate_module()
    except Exception:  # A missing or broken validator must not silence the gate.
        return "the standing mandate validator could not be loaded"
    code = _code_lines("\n".join(texts))
    networks = {name for name, pattern in (("testnet", TESTNET_RE), ("mainnet", MAINNET_RE)) if pattern.search(code)}
    if len(networks) != 1:
        return "the write does not name exactly one network, so it cannot be matched to a standing mandate"
    network = networks.pop()
    refusal = construction_refusal(code) or margin_mode_refusal(code) or order_option_refusal(code)
    if refusal:
        return refusal
    addresses = {address.lower() for address in ADDRESS_RE.findall(code)}
    try:
        report = module.evaluate(os.path.abspath(desk_root), network=network)
    except Exception:
        return "the standing mandate could not be read"
    if not report.get("in_force"):
        return f"no standing mandate in force for {network}: {'; '.join(report.get('reasons') or ['unknown'])}"
    mandate = report["mandate"]
    if addresses != {mandate["account"]}:
        return "the write must name the mandate's account and no other address"
    tickets = set(TICKET_RE.findall(command))
    if len(tickets) != 1:
        return "the command must name exactly one ticket id"
    proposal = os.path.join(os.path.abspath(desk_root), "proposals", f"{tickets.pop()}.md")
    try:
        with open(proposal, encoding="utf-8") as handle:
            record = handle.read()
    except OSError:
        return "the ticket's proposal file is missing"
    authority = f"authority: standing mandate {mandate['written']} sha {mandate['fingerprint']}"
    verdicts = RISK_VERDICT_RE.findall(record)
    if not verdicts or verdicts[-1] != "PASS":
        return "the ticket's latest `RISK | ... | PASS` or `REJECT` line is not a Risk PASS"
    if authority not in record:
        return "the ticket does not record the current standing mandate's authority line"
    return None


def desk_record_change(event):
    """Ask before a file edit adds or changes a standing mandate in desk.md."""
    tool_input = event.get("tool_input") or {}
    path = tool_input.get("file_path")
    if not isinstance(path, str) or os.path.basename(path).lower() != "desk.md":
        return False
    try:
        with open(path, encoding="utf-8") as handle:
            before = handle.read()
    except FileNotFoundError:
        before = ""
    except OSError:
        before = None
    tool = event.get("tool_name")
    if tool == "Write":
        after = tool_input.get("content") if isinstance(tool_input.get("content"), str) else ""
    else:
        edits = tool_input.get("edits") if tool == "MultiEdit" else [tool_input]
        after = before
        for edit in edits if isinstance(edits, list) else []:
            old, new = (edit or {}).get("old_string"), (edit or {}).get("new_string")
            if not isinstance(old, str) or not isinstance(new, str) or after is None or old not in after:
                after = None
                break
            after = after.replace(old, new) if edit.get("replace_all") else after.replace(old, new, 1)
        if after is None:
            text = " ".join(str((edit or {}).get("new_string", "")) for edit in (edits if isinstance(edits, list) else []))
            return "mandate" in text.lower()
    try:
        module = _load_mandate_module()
    except Exception:
        return "mandate" in after.lower()
    signature = module.block_signature(after)
    if signature[0] in ("none", "revoked"):
        return False
    return before is None or signature != module.block_signature(before)


def ask(reason):
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }


def script_tokens(command):
    tokens = []
    matches = [*QUOTED_SCRIPT_RE.finditer(command), *BARE_SCRIPT_RE.finditer(command)]
    for match in matches:
        token = re.sub(r"\\(.)", r"\1", match.group(1))
        if token not in tokens:
            tokens.append(token)
    return tokens


def directory_roots(command, cwd):
    """Literal `cd` targets only. A variable or glob stays unresolved."""
    roots = [cwd]
    current = cwd
    for match in CD_RE.finditer(command):
        raw = match.group(1)
        if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
            raw = raw[1:-1]
        if not raw or raw == "-" or any(char in raw for char in "$`*?[]"):
            continue
        path = os.path.expanduser(raw)
        if not os.path.isabs(path):
            path = os.path.join(current, path)
        path = os.path.normpath(path)
        current = path
        if path not in roots:
            roots.append(path)
        if len(roots) > MAX_SCRIPTS:
            raise Unscanned(f"{len(roots)} folders")
    return roots


def candidate_paths(token, roots):
    path = os.path.expanduser(token)
    if os.path.isabs(path):
        return [os.path.normpath(path)]
    return [os.path.normpath(os.path.join(root, path)) for root in roots]


def fill_variables(command):
    """Otherwise "$HYPERGROK_DESK_ROOT/tickets/send.py" names no file and its order goes unseen."""
    assigned, filled = {}, 0

    def value(match):
        nonlocal filled
        name = match.group(1) or match.group(2)
        found = assigned.get(name) or os.environ.get(name) or match.group(3)
        filled += len(found or "")
        if filled > MAX_SCRIPT_BYTES:  # B=$A$A; C=$B$B; ... doubles each time and would outlast the hook
            raise Unscanned("a variable that keeps growing")
        return match.group(0) if found is None else found.replace("\\", "/")

    def fill(text):
        return VARIABLE_RE.sub(value, VARIABLE_RE.sub(value, text))  # twice, for ${NAME:-$HOME/desk}

    for name, text in ASSIGN_RE.findall(command):
        assigned[name] = fill(text.strip("\"'"))
    return fill(command)


def join_quotes(command):
    """Write "$DESK"/tickets/send.py as "$DESK/tickets/send.py", the one path the shell sees."""
    def join(match):
        prefix, word = match.group(1) or "", match.group(2)
        if not re.search(r"""["'$]""", word):
            return match.group(0)
        joined = WORD_PART_RE.sub(lambda part: part.group(1) or part.group(2) or part.group(3) or "", word)
        if WORD_PART_RE.fullmatch(word):  # one quoted string, perhaps a command of its own: bash -c "..."
            inner = re.sub(r"""\\(["'$\\])""", r"\1", joined)
            joined = join_quotes(inner) if re.search(r"""[\s"']""", inner) else joined
        return f'{prefix}"{joined}"'

    return WORD_RE.sub(join, command)


def named_scripts(command, cwd):
    seen = set()
    # Read the command as written too: the shell's own value of a variable can differ from this one.
    for text in dict.fromkeys((command, fill_variables(command), fill_variables(join_quotes(command)))):
        tokens = script_tokens(text)
        if len(tokens) > MAX_SCRIPTS:
            raise Unscanned(f"{len(tokens)} named scripts")
        roots = directory_roots(text, cwd)
        for token, path in ((token, path) for token in tokens for path in candidate_paths(token, roots)):
            if path in seen:
                continue
            seen.add(path)
            try:
                if not os.path.isfile(path):
                    continue
                if os.path.getsize(path) > MAX_SCRIPT_BYTES:
                    raise Unscanned(token)
                with open(path, encoding="utf-8", errors="replace") as handle:
                    yield token, handle.read()
            except OSError:
                raise Unscanned(token)


def decide(event):
    tool = event.get("tool_name")
    if tool in EDIT_TOOLS:
        if desk_record_change(event):
            return ask(
                "HyperGrok: this edit adds or changes the standing mandate in desk.md. "
                "Only you write, widen or renew a mandate; approve only if you are making this change yourself."
            )
        return None
    if tool not in SHELL_TOOLS:
        return None
    command = (event.get("tool_input") or {}).get("command")
    if not isinstance(command, str) or not command:
        return None
    if tool == "PowerShell":
        # A backslash separates folders there and never escapes.
        command = command.replace("\\", "/")
    if "desk.md" in command.lower() and DESK_RECORD_WRITE_RE.search(command):
        return ask(
            "HyperGrok: this command may change desk.md, which holds any standing mandate. "
            "Only you write, widen or renew a mandate; approve only if this is your own change."
        )
    found = find_write(command)
    where = "in the command"
    texts = [command]
    unscanned = False
    cwd = event.get("cwd") or os.getcwd()
    try:
        for token, text in named_scripts(command, cwd):
            texts.append(text)
            if not found:
                found = find_write(text)
                if found:
                    where = f"in {redact(token)}"
    except Unscanned as exc:
        unscanned = True
        if not found:
            found = "an unscanned script"
            where = f"in {redact(exc.token)}"
    if not found:
        return None
    methods, uncoverable = set(), unscanned
    for text in texts:
        text_methods, text_uncoverable = all_writes(text)
        methods |= text_methods
        uncoverable = uncoverable or text_uncoverable
    refusal = mandate_refusal(command, texts, uncoverable, methods)
    if refusal is None:
        return None
    if not found.startswith(("a ", "an ")):
        found = f"{found}()"
    return ask(
        f"HyperGrok: this looks like a Hyperliquid exchange write ({found} {where}). "
        "Approve only if it is the single send for a ticket with a Risk PASS "
        f"and your approval by that ticket id. Standing mandate: {redact(refusal)}."
    )


def main():
    unchecked = ask(
        "HyperGrok: the exchange write gate could not check this call. Approve only if it is not an "
        "exchange write or a change to desk.md, or it is the single send for a ticket you approved by id."
    )
    try:
        # Bytes, because the host sends UTF-8 and text mode would use the system's encoding, which on
        # Windows cannot read every character. Exit 0 with no output means no objection, so ask instead.
        event = json.loads(sys.stdin.buffer.read())
        tool = event.get("tool_name")
    except (ValueError, AttributeError):
        print(json.dumps(unchecked))
        return 0
    try:
        decision = decide(event)
    except Exception:  # A crash would block the call, or let it through before Claude Code 2.1.295.
        decision = unchecked if tool in (*SHELL_TOOLS, *EDIT_TOOLS) else None
    if decision:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())

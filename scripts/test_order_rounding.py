#!/usr/bin/env python3
"""Run the published order code against stand-ins: no SDK, wallet, signature or venue."""
import ast
import json
import os
import shutil
import subprocess
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from decimal import Decimal, ROUND_DOWN, ROUND_UP, ROUND_HALF_UP
from pathlib import Path
import random
import re
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / 'skills/hyperliquid-orders/SKILL.md').read_text()
header = re.search(r'```python\n(.*?)\n```', text, re.S).group(1)
tree = ast.parse(header)
# Execute only the pure helpers, never the header's account or Exchange setup.
helpers = ast.Module(body=[node for node in tree.body if isinstance(node, ast.FunctionDef)
                         and node.name in {'round_px', 'round_sz', 'bounded_px'}], type_ignores=[])
namespace = dict(Decimal=Decimal, ROUND_DOWN=ROUND_DOWN, ROUND_UP=ROUND_UP,
                 ROUND_HALF_UP=ROUND_HALF_UP, SZ_DECIMALS={'ETH': 4, 'BTC': 5, 'TINY': 0})
exec(compile(helpers, '<published order helpers>', 'exec'), namespace)

advanced = (ROOT / 'skills/hyperliquid-advanced/SKILL.md').read_text()
spot_header = re.search(r'## Spot orders.*?```python\n(.*?)\n```', advanced, re.S).group(1)
spot_tree = ast.parse(spot_header)
spot_helpers = ast.Module(body=[node for node in spot_tree.body if isinstance(node, ast.FunctionDef)
                              and node.name in {'round_px_spot', 'round_sz_spot', 'bounded_px_spot'}],
                          type_ignores=[])
spot_namespace = dict(Decimal=Decimal, ROUND_DOWN=ROUND_DOWN, ROUND_UP=ROUND_UP,
                      ROUND_HALF_UP=ROUND_HALF_UP, base_dec=3)
exec(compile(spot_helpers, '<published spot helpers>', 'exec'), spot_namespace)


NOW = 1_800_000_000_000


class OfflineExchange:
    """Stands in for the SDK client: any method call becomes one `post`, as the SDK does after signing."""

    vault_address = None
    wallet = 'offline-wallet'

    def __init__(self, wallet, base_url, account_address, timeout=None):
        self.base_url, self.timeout, self.expires_after, self.sent = base_url, timeout, None, []

    def set_expires_after(self, value):
        self.expires_after = value

    def post(self, path, payload):
        self.sent.append({**payload, 'printed': sys.stdout.getvalue()})
        return {'status': 'ok', 'response': {'type': 'default'}}

    def _post_action(self, action, signature, nonce):
        return self.post('offline', {'nonce': nonce, 'expiresAfter': self.expires_after, 'name': action['type'],
                                     'action': action, 'signature': signature})

    def __getattr__(self, name):
        return lambda *args, **options: self.post('offline', {
            'nonce': NOW, 'expiresAfter': self.expires_after, 'name': name, 'args': args, 'options': options})


def offline_info(size='0.5', timeout=None, **_):
    return SimpleNamespace(
        timeout=timeout, name_to_asset=lambda _: 1, name_to_coin={'PURR/USDC': 'PURR/USDC', 'HYPE/USDC': '@107'},
        meta=lambda: {'universe': [{'name': 'ETH', 'szDecimals': 4}]}, all_mids=lambda: {'ETH': '3000.05'},
        spot_meta=lambda: {'universe': [{'name': 'PURR/USDC', 'tokens': [1, 0]}, {'name': '@107', 'tokens': [150, 0]}],
                           'tokens': [{'index': 1, 'szDecimals': 0}, {'index': 150, 'szDecimals': 2}]},
        user_state=lambda _: {'assetPositions': [{'position': {'coin': 'ETH', 'szi': size}}]},
        post=lambda *_: {'leverage': {'type': 'cross', 'value': 3}})


OFFLINE_MODULES = {
    'eth_account': SimpleNamespace(Account=SimpleNamespace(from_key=lambda _: 'offline-wallet')),
    'hyperliquid': SimpleNamespace(), 'hyperliquid.exchange': SimpleNamespace(Exchange=OfflineExchange),
    'hyperliquid.info': SimpleNamespace(Info=lambda *_, **options: offline_info(**options)),
    'hyperliquid.utils': SimpleNamespace(constants=SimpleNamespace(MAINNET_API_URL='mainnet', TESTNET_API_URL='testnet')),
    'hyperliquid.utils.signing': SimpleNamespace(
        get_timestamp_ms=lambda: NOW, sign_l1_action=lambda _wallet, action, _vault, nonce, expires_after, _mainnet: (action, nonce, expires_after),
        float_to_wire=lambda value: f"{Decimal(f'{value:.8f}').normalize():f}"),
    'hyperliquid.utils.types': SimpleNamespace(
        Cloid=SimpleNamespace(from_str=lambda raw: SimpleNamespace(to_raw=lambda: raw))),
}


def python_blocks(name):
    return re.findall(r'```python\n(.*?)\n```', (ROOT / f'skills/hyperliquid-{name}/SKILL.md').read_text(), re.S)


def run_published(block, scope):
    """Run one published snippet; return what it sent, what it printed and whether it refused."""
    sent = scope['exchange'].sent if 'exchange' in scope else []
    before, refused, output = len(sent), False, StringIO()
    with patch.dict(sys.modules, OFFLINE_MODULES), redirect_stdout(output):
        try:
            exec(compile(block.replace('"0x..."', repr('0x' + '0' * 32)), '<published snippet>', 'exec'), scope)
        except SystemExit:
            refused = True
    return sent[before:], output.getvalue(), refused


def published_header(ticket_expiry=NOW + 1_800_000, network=None, size='0.5'):
    """The whole published header, with stand-ins for the SDK, the key and the network."""
    environ = {'HYPERLIQUID_PRIVATE_KEY': 'offline-fixture', 'HYPERLIQUID_ACCOUNT_ADDRESS': 'offline-account'}
    if network:
        environ['HYPERLIQUID_NETWORK'] = network
    scope = {'oid': 1}
    with patch.dict('os.environ', environ, clear=True):
        run_published(header, scope)
    if ticket_expiry is not None:
        scope['TICKET_EXPIRY_MS'] = ticket_expiry
    scope['info'].user_state = offline_info(size).user_state
    return scope


def orders_in(payload):
    if payload['name'] == 'bulk_orders':
        return payload['args'][0]
    return [payload['options']] if payload['name'] in ('order', 'modify_order') else []


class PublishedSendsTest(unittest.TestCase):
    SENDS = [(name, block) for name in ('orders', 'positions', 'advanced') for block in python_blocks(name)
             if re.search(r'exchange\.\w+\(|= send_l1\(', block) and block != header and 'def send_l1' not in block]

    def block(self, *marks):
        found, = [block for _, block in self.SENDS if all(mark in block for mark in marks)]
        return found

    def test_testnet_is_the_default_and_mainnet_is_asked_for_by_name(self):
        for network, expected in ((None, 'testnet'), ('testnet', 'testnet'), ('typo', 'testnet'), ('mainnet', 'mainnet')):
            with self.subTest(network=network):
                scope = published_header(network=network)
                self.assertEqual(scope['exchange'].base_url, expected)
                self.assertEqual((scope['exchange'].timeout, scope['info'].timeout), (15, 15))
        self.assertIn('const isTestnet = (process.env.HYPERLIQUID_NETWORK ?? "testnet") !== "mainnet";', text)

    def test_every_send_is_recorded_first_and_carries_a_deadline_inside_the_ticket(self):
        self.assertEqual(len(self.SENDS), 12)
        send_l1, = [block for block in python_blocks('advanced') if 'def send_l1' in block]
        for expiry, deadline in ((NOW + 1_800_000, NOW + 60_000), (NOW + 20_000, NOW + 20_000), (NOW, None), (None, None)):
            for name, block in self.SENDS:
                with self.subTest(skill=name, block=block.splitlines()[0], expiry=expiry):
                    scope = published_header(expiry)
                    if 'send_l1(' in block:  # the others must bring their own imports
                        run_published(send_l1, scope)
                    sent, _, refused = run_published(block, scope)
                    self.assertEqual(refused, deadline is None)
                    self.assertEqual(bool(sent), deadline is not None)
                    for payload in sent:
                        self.assertEqual(payload['expiresAfter'], deadline)
                        self.assertIn(f"nonce {payload['nonce']} expiresAfter {deadline}", payload['printed'])
                        if 'signature' in payload:
                            self.assertEqual(payload['signature'], (payload['action'], payload['nonce'], deadline))
                        cloids = [order['cloid'].to_raw() for order in orders_in(payload)]
                        self.assertEqual(len(set(cloids)), len(cloids), 'one cloid per order')
                        for cloid in cloids:
                            self.assertIn(cloid, payload['printed'], 'every cloid is printed before the send')
        for line in ('const ticketExpiryMs = 0;', 'console.log("expiresAfter", deadline); return deadline;',
                     'console.log("nonce", nonce); return nonce;',
                     'const deadline = Math.min(Date.now() + 60_000, ticketExpiryMs);', 'if (deadline <= Date.now()) throw',
                     'new ExchangeClient({ transport, wallet, defaultExpiresAfter, nonceManager })'):
            self.assertIn(line, text)

    def test_a_spot_pair_listed_by_number_resolves(self):
        scope = published_header()
        sent, _, _ = run_published(self.block('pair_name = ').replace('PURR/USDC', 'HYPE/USDC'), scope)
        self.assertEqual((len(sent), scope['base_dec']), (1, 2))

    def test_every_client_has_a_timeout(self):
        clients = [line for path in sorted((ROOT / 'skills').glob('*/SKILL.md')) for line in path.read_text().splitlines()
                   if re.match(r'(info = Info|exchange = Exchange)\(', line)]
        self.assertEqual(len(clients), 6)
        for line in clients:
            self.assertIn('timeout=15)', line)

    def test_the_watch_log_names_its_endpoint_and_account(self):
        watch, = [block for block in python_blocks('websocket') if 'def on_msg' in block]
        for environ, expected in (({}, ('testnet', None)), ({'HYPERLIQUID_NETWORK': 'Mainnet'}, ('testnet', None)),
                                  ({'HYPERLIQUID_NETWORK': 'mainnet', 'HYPERLIQUID_ACCOUNT_ADDRESS': '0xabc'}, ('mainnet', '0xabc'))):
            log = StringIO()
            scope = {'open': lambda *_: log}
            with patch.dict('os.environ', environ, clear=True):
                run_published(watch.split('info = Info(')[0], scope)
            scope['on_msg']({'channel': 'bbo', 'data': {}})
            line = json.loads(log.getvalue())
            self.assertEqual((line['api'], line['account']), expected)

    def test_the_market_style_order_is_immediate_and_bounded(self):
        (payload,), _, _ = run_published(self.block('slippage', '"Ioc"', 'reduce_only=False'), published_header())
        _, is_buy, _, price, kind = payload['args']
        self.assertTrue(is_buy)
        self.assertEqual(kind, {'limit': {'tif': 'Ioc'}})
        self.assertTrue(Decimal('3000.05') < Decimal(str(price)) <= Decimal('3000.05') * Decimal('1.002'))

    def test_protective_orders_only_reduce_and_can_fill_past_their_trigger(self):
        stop = self.block('pos = ', '"tpsl": "sl"')
        for size, buys in (('0.5', False), ('-0.5', True)):
            with self.subTest(size=size):
                (payload,), _, _ = run_published(stop, published_header(size=size))
                _, is_buy, amount, worst, kind = payload['args']
                self.assertEqual((is_buy, amount), (buys, 0.5))
                self.assertTrue(payload['options']['reduce_only'])
                self.assertEqual((kind['trigger']['tpsl'], kind['trigger']['isMarket']), ('sl', True))
                self.assertAlmostEqual(worst / kind['trigger']['triggerPx'], 1.05 if buys else 0.95, places=3)
        (payload,), _, _ = run_published(self.block('normalTpsl'), published_header())
        entry, *children = payload['args'][0]
        self.assertEqual(payload['options'], {'grouping': 'normalTpsl'})
        self.assertEqual((entry['is_buy'], entry['reduce_only']), (True, False))
        triggers = {}
        for child in children:
            self.assertEqual((child['is_buy'], child['reduce_only'], child['sz']), (False, True, entry['sz']))
            trigger = child['order_type']['trigger']
            self.assertTrue(trigger['isMarket'])
            triggers[trigger['tpsl']] = trigger['triggerPx']
            self.assertAlmostEqual(child['limit_px'] / trigger['triggerPx'], {'sl': 0.95, 'tp': 0.99}[trigger['tpsl']], places=3)
        self.assertTrue(triggers['sl'] < entry['limit_px'] < triggers['tp'])
        scope = published_header()
        for block in python_blocks('advanced'):
            if 'def send_l1' in block or '"trailingStop"' in block:
                sent, _, _ = run_published(block, scope)
        self.assertEqual((sent[0]['action']['reduceOnly'], sent[0]['action']['isBuy']), (True, False))

    def test_an_added_stop_is_no_larger_than_its_ticket_or_the_position(self):
        for size, expected in (('2.5', 0.51), ('-2.5', 0.51), ('0.3', 0.3)):
            with self.subTest(size=size):
                (payload,), _, _ = run_published(self.block('ticket_sz'), published_header(size=size))
                self.assertEqual(payload['args'][1:3], (size.startswith('-'), expected))

    def test_limit_prices_never_round_past_the_ticket(self):
        for block, price in ((self.block('"3000"', '"Gtc"', 'exchange.order('), '3000'), (self.block('modify_order'), '2995'),
                             (self.block('normalTpsl'), '3000')):
            with self.subTest(price=price):
                (payload,), _, _ = run_published(block.replace(f'"{price}"', f'"{price}.06"'), published_header())
                sent = orders_in(payload)[0].get('limit_px') or payload['args'][4 if payload['name'] == 'modify_order' else 3]
                self.assertEqual(sent, float(price))

    def test_only_an_answer_from_the_exchange_reads_as_a_rejection(self):
        reader, = [block for block in python_blocks('orders') if 'ACTION REJECTED' in block]

        def ok(*statuses):
            return {'status': 'ok', 'response': {'type': 'order', 'data': {'statuses': list(statuses)}}}
        for reply, expected in (
            (ok({'resting': {'oid': 7}}, 'waitingForFill'), 'resting oid 7\nwaitingForFill\n'),
            (ok({'filled': {'totalSz': '1', 'avgPx': '2', 'oid': 3}}, {'error': 'x'}), 'filled 1 @ 2 oid 3\nREJECTED: x\n'),
            ({'status': 'err', 'response': 'no'}, 'ACTION REJECTED'),
            (ok({'new': 1}), 'UNKNOWN STATUS, do not resend'),
            ({'status': 'ok', 'response': {}}, 'UNKNOWN STATUS, do not resend'), (ok(), 'UNKNOWN STATUS, do not resend'),
            ({'status': 'ok', 'response': {'type': 'default'}}, 'success\n'),
            ({'error': 'Could not parse JSON: <html>'}, 'UNKNOWN RESULT, do not resend'),
            (None, 'UNKNOWN RESULT, do not resend'), ([], 'UNKNOWN RESULT, do not resend'),
        ):
            with self.subTest(reply=reply):
                self.assertTrue(run_published(reader, {'res': reply})[1].startswith(expected))


class PublishedLiquidationCheckTest(unittest.TestCase):
    def passes(self, side, entry, stop_fill, leverage, tier_max, held=None):
        """Work the published lines through for a one-unit ticket, with an optional (entry, margin) unit already open."""
        skill = (ROOT / 'skills/desk-risk-limits/SKILL.md').read_text()
        rule, = re.findall(r'^check +isolated margin only: .*?(?=^open_risk_after)', skill, re.M | re.S)
        self.assertIn('size-weighted average entry', rule)
        checks = dict(zip(('long', 'short'), re.findall(r'stop_fill [<>] liq_est', rule)))
        estimates = {name: line for line, name in re.findall(r'(\(entry_after .*?)   \((long|short)\)', rule)}
        margin_rate, = re.findall(r' m = (.*?)   ', rule)
        margin_unit, = re.findall(r' margin_unit = (.*?)\n', rule)
        held_entry, held_margin = held or (0, 0)
        scope = {'size_after': 2 if held else 1, 'entry_after': (entry + held_entry) / (2 if held else 1),
                 'margin_needed': entry / leverage, 'marginUsed': held_margin + 7, 'unrealizedPnl': 7,
                 'tier_max_leverage': tier_max, 'stop_fill': stop_fill}
        def work(text):
            return eval(text.replace(' x ', ' * ').replace('tier max leverage', 'tier_max_leverage').replace("open position's ", ''), scope)
        if not held:
            scope['marginUsed'] = scope['unrealizedPnl'] = 0
        scope['m'], scope['margin_unit'] = work(margin_rate), work(margin_unit)
        scope['liq_est'] = work(estimates[side])
        return work(checks[side])

    def test_a_stop_beyond_liquidation_fails(self):
        """Liquidation prices follow Hyperliquid's formula, which matched 82 live isolated positions on 2026-12-25."""
        for side, entry, leverage, tier_max, held, liquidation in (
                ('long', 100, 10, 10, None, 94.7368), ('short', 100, 10, 10, None, 104.7619), ('long', 100, 20, 25, None, 96.9388),
                ('long', 95.5, 10, 10, (100, 10), 92.6053), ('long', 100, 10, 10, (90, 9), 90)):
            inside, beyond = (0.01, -0.01) if side == 'long' else (-0.01, 0.01)
            self.assertTrue(self.passes(side, entry, liquidation + inside, leverage, tier_max, held))
            self.assertFalse(self.passes(side, entry, liquidation + beyond, leverage, tier_max, held))


@unittest.skipUnless(shutil.which('jq') or os.environ.get('CI'), 'jq is not installed')
class PublishedDayPnlTest(unittest.TestCase):
    MIDNIGHT = NOW // 86_400_000 * 86_400_000

    def day_pnl(self, pnl, value):
        """Run the published filter on a made-up history: minutes from 00:00 UTC and the value then."""
        account = (ROOT / 'skills/hyperliquid-account/SKILL.md').read_text()
        program = re.search(r"--arg w \"\$W\" '(\(\(now/86400.*?)'\n```", account, re.S).group(1)
        program = program.replace('now', str(NOW // 1000), 1)
        history = [['perpDay', {name: [[self.MIDNIGHT + minutes * 60_000, str(amount)] for minutes, amount in points]
                                for name, points in (('pnlHistory', pnl), ('accountValueHistory', value))}]]
        run = subprocess.run(['jq', '-c', '--arg', 'w', 'perpDay', program], input=json.dumps(history),
                             capture_output=True, text=True, check=True)
        result = json.loads(run.stdout)
        return result['equity'], [(row['pnl'], row['pct'] and round(row['pct'], 6)) for row in result['day_pnl']]

    def test_figures_run_from_both_sides_of_midnight(self):
        self.assertEqual(self.day_pnl([(-700, 5), (-106, 50), (34, -100), (300, -250)],
                                      [(-700, 20_000), (-106, 10_000), (34, 9_850), (300, 9_700)]),
                         (10_000, [(-300, -3), (-150, -1.5)]))

    def test_an_account_funded_today_uses_its_first_funded_value(self):
        self.assertEqual(self.day_pnl([(-106, 0), (34, 0), (300, -20)], [(-106, 0), (34, 0), (90, 1_000), (300, 980)]),
                         (1_000, [(-20, -2), (-20, -2)]))

    def test_equity_withdrawn_before_midnight_is_not_the_base(self):
        self.assertEqual(self.day_pnl([(-106, 0), (34, 0), (300, -50)], [(-700, 10_000), (-106, 0), (34, 0), (90, 1_000), (300, 950)]),
                         (1_000, [(-50, -5), (-50, -5)]))

    def test_an_empty_account_has_no_percentage(self):
        self.assertEqual(self.day_pnl([(-106, 0), (34, 0)], [(-106, 0), (34, 0)]), (None, [(0, None), (0, None)]))


@unittest.skipUnless(shutil.which('jq') or os.environ.get('CI'), 'jq is not installed')
class PublishedProtectionCheckTest(unittest.TestCase):
    def test_a_stop_still_waiting_on_its_entry_is_left_out(self):
        positions = (ROOT / 'skills/hyperliquid-positions/SKILL.md').read_text()
        program = re.search(r"jq '(\[\.\[\]\.children.*?)'\n```", positions, re.S).group(1)
        stop = {'coin': 'ETH', 'side': 'A', 'isTrigger': True, 'reduceOnly': True}
        orders = [{'coin': 'ETH', 'side': 'B', 'oid': 1, 'isTrigger': False, 'children': [{**stop, 'oid': 2}]},
                  {**stop, 'oid': 2, 'children': []}, {**stop, 'oid': 3, 'children': []}]
        run = subprocess.run(['jq', '-c', program], input=json.dumps(orders), capture_output=True, text=True, check=True)
        self.assertEqual([order['oid'] for order in json.loads(run.stdout)], [3])


class OrderRoundingTest(unittest.TestCase):
    def test_published_close_keeps_ticket_bound_for_longs_and_shorts(self):
        positions = (ROOT / 'skills/hyperliquid-positions/SKILL.md').read_text()
        snippet = re.search(r'## Close a position.*?```python\n(.*?)\n```', positions, re.S).group(1)
        for signed_size, reference in (('0.1234', '3000.04'), ('-0.1234', '3000.06')):
            with self.subTest(size=signed_size):
                sent, deadlines = [], []
                info = SimpleNamespace(
                    user_state=lambda _: {'assetPositions': [{'position': {'coin': 'ETH', 'szi': signed_size}}]},
                    all_mids=lambda: {'ETH': reference},
                )
                exchange = SimpleNamespace(order=lambda *args, **kwargs: sent.append((args, kwargs)))
                scope = dict(namespace, info=info, exchange=exchange, ACCOUNT='offline-fixture',
                             new_cloid=lambda: SimpleNamespace(to_raw=lambda: 'offline-cloid'),
                             set_deadline=lambda: deadlines.append(len(sent)))
                with redirect_stdout(StringIO()):
                    exec(compile(snippet, '<published close>', 'exec'), scope)
                self.assertEqual(len(sent), 1)
                self.assertEqual(deadlines, [0], 'the deadline is set once, before the send')
                (coin, buy, size, price, order_type), options = sent[0]
                self.assertEqual(coin, 'ETH')
                self.assertEqual(buy, Decimal(signed_size) < 0)
                self.assertEqual(Decimal(str(size)), abs(Decimal(signed_size)))
                self.assertEqual(order_type, {'limit': {'tif': 'Ioc'}})
                self.assertTrue(options['reduce_only'])
                bound = Decimal(reference) * (1 + Decimal('0.003') if buy else 1 - Decimal('0.003'))
                encoded_price = Decimal(format(price, '.8f'))
                self.assertTrue(encoded_price <= bound if buy else encoded_price >= bound)

    def test_published_readiness_requires_matching_role_and_unexpired_named_agent(self):
        setup = (ROOT / 'skills/hyperliquid-setup/SKILL.md').read_text()
        snippet = re.search(r'## 5\. Readiness check.*?```python\n(.*?)\n```', setup, re.S).group(1)
        tree = ast.parse(snippet)
        # Inject offline substitutes instead of importing an SDK or reading host secrets.
        tree.body = [node for node in tree.body if not isinstance(node, (ast.Import, ast.ImportFrom))]
        code = compile(tree, '<published readiness>', 'exec')
        for role, acts_for, expiry, expected, mode, equity in (
            ('agent', 'account', 1000001, True, 'default', '0.5'),
            ('agent', 'account', 1000001, True, 'unifiedAccount', '1000'),
            ('agent', 'account', 1000001, True, 'portfolioMargin', '1000'),
            ('agent', 'account', 999999, False, 'default', '0.5'),
            ('missing', 'account', 1000001, False, 'default', '0.5'),
            ('agent', 'different-account', 1000001, False, 'default', '0.5'),
            ('agent', 'account', None, False, 'default', '0.5'),
        ):
            with self.subTest(role=role, account=acts_for, expiry=expiry, mode=mode):
                agents = [] if expiry is None else [{'address': 'agent', 'validUntil': expiry, 'name': 'desk'}]
                info = SimpleNamespace(
                    user_role=lambda _: {'role': role, 'data': {'user': acts_for}},
                    extra_agents=lambda _: agents,
                    user_state=lambda _: {'marginSummary': {'accountValue': '0.5'}, 'assetPositions': []},
                    spot_user_state=lambda _: {'balances': [{'coin': '+10', 'total': '3'}, {'token': 150, 'total': '7'}, {'token': 0, 'total': '1000'}]},
                    query_user_abstraction_state=lambda _: mode,
                )
                scope = dict(
                    os=SimpleNamespace(environ={'HYPERLIQUID_NETWORK': 'testnet',
                                                'HYPERLIQUID_ACCOUNT_ADDRESS': 'account',
                                                'HYPERLIQUID_PRIVATE_KEY': 'offline-fixture'}),
                    time=SimpleNamespace(time=lambda: 1000),
                    eth_account=SimpleNamespace(Account=SimpleNamespace(from_key=lambda _: SimpleNamespace(address='agent'))),
                    Info=lambda *args, **kwargs: info,
                    constants=SimpleNamespace(MAINNET_API_URL='mainnet-fixture', TESTNET_API_URL='testnet-fixture'),
                )
                with redirect_stdout(StringIO()) as output:
                    exec(code, scope)
                self.assertEqual(scope['approved'], expected)
                self.assertIn(f'mode={mode} account_value={equity} ', output.getvalue())

    def test_typescript_trigger_bounds(self):
        # Inspect the published grouped-order arguments without running a wallet or SDK.
        ts = text.split('## TypeScript (`@nktkas/hyperliquid`)', 1)[1].split('## Raw wire format', 1)[0]
        children = re.findall(
            r'b: false, p: boundedPrice\("([0-9.]+)", "([0-9.]+)", false, szDec\), s: "0.51", r: true, .*?'
            r'triggerPx: "([0-9.]+)", tpsl: "(tp|sl)"', ts,
        )
        self.assertEqual(len(children), 2)
        self.assertEqual({kind for *_, kind in children}, {'tp', 'sl'})
        for reference, slippage, trigger, kind in children:
            with self.subTest(kind=kind):
                self.assertEqual(reference, trigger)
                floor = Decimal(trigger) * (1 - Decimal(slippage))
                encoded = Decimal(str(namespace['bounded_px']('ETH', trigger, slippage, False)))
                self.assertGreaterEqual(encoded, floor)
                self.assertLess(encoded, Decimal(trigger))
        self.assertIn('toDecimalPlaces(0, isBuy ? Decimal.ROUND_DOWN : Decimal.ROUND_UP)', ts)
        self.assertNotIn("SDK's documented directional rounding", ts)
        bracket = ts[ts.index('c: cEntry }'):]
        self.assertEqual(re.search(r'grouping: "(\w+)"', bracket).group(1), 'normalTpsl')
        trailing, = re.findall(r'const action = \{ type: "trailingStop".*?\};', advanced, re.S)
        self.assertIn('isBuy: false, sz: "0.51", reduceOnly: true', trailing)

    def test_buy_ceiling_and_sell_floor(self):
        bound = namespace['bounded_px']
        self.assertEqual(bound('ETH', '3000.06', '0', True), 3000.0)
        self.assertEqual(bound('ETH', '3000.04', '0', False), 3000.1)
        for coin in ('ETH', 'BTC', 'TINY'):
            for reference in ('0.123456', '1.234567', '99.9999', '3000.06', '99999.9', '117234.5'):
                for slippage in ('0', '0.002', '0.05'):
                    for buy in (True, False):
                        actual = Decimal(str(bound(coin, reference, slippage, buy)))
                        maximum = Decimal(reference) * (1 + Decimal(slippage) if buy else 1 - Decimal(slippage))
                        self.assertTrue(actual <= maximum if buy else actual >= maximum)
                        self.assertGreater(actual, 0)
                        # Venue permits integer prices regardless of significant figures.
                        if actual != actual.to_integral_value():
                            self.assertLessEqual(len(actual.normalize().as_tuple().digits), 5)
                            self.assertGreaterEqual(actual.normalize().as_tuple().exponent,
                                                    -(6 - namespace['SZ_DECIMALS'][coin]))

    def test_round_number_wire_drops_trailing_zeros(self):
        """SDK 0.24.0 float_to_wire strips trailing zeros; an integer price stays an integer string."""
        def float_to_wire(value):
            rounded = f"{float(value):.8f}"
            if abs(float(rounded) - float(value)) >= 1e-12:
                raise ValueError(rounded)
            return f"{Decimal(rounded).normalize():f}"

        for coin, reference, wire in (
            ("ETH", "999.996", "1000"),
            ("TINY", "9999.96", "10000"),
            ("BTC", "99999.9", "100000"),
        ):
            with self.subTest(coin=coin, reference=reference):
                self.assertEqual(float_to_wire(namespace["bounded_px"](coin, reference, "0", False)), wire)

    def test_whole_dollar_precision(self):
        self.assertEqual(namespace['round_px']('BTC', '117234.5', rounding=ROUND_DOWN), 117234)
        self.assertEqual(namespace['round_px']('BTC', '117234.5', rounding=ROUND_UP), 117235)

    def test_size_never_increases(self):
        self.assertEqual(namespace['round_sz']('ETH', '0.29'), 0.29)
        self.assertEqual(namespace['round_sz']('ETH', '0.12349'), 0.1234)

    def test_invalid_values_fail_before_sdk(self):
        for helper in ('round_px', 'round_sz'):
            for invalid in ('NaN', 'Infinity', '-Infinity', '0', '-1', '0.0000000001'):
                with self.subTest(helper=helper, value=invalid), self.assertRaises(ValueError):
                    namespace[helper]('ETH', invalid)
        for invalid in ('NaN', 'Infinity', '-0.1', '1', '2'):
            with self.subTest(slippage=invalid), self.assertRaises(ValueError):
                namespace['bounded_px']('ETH', '3000', invalid, True)

    def test_spot_decimal_input_and_integer_exception(self):
        spot_namespace['base_dec'] = 3
        price = spot_namespace['round_px_spot']
        size = spot_namespace['round_sz_spot']
        self.assertEqual(price('0.123456'), Decimal('0.12346'))
        self.assertEqual(price('117234'), Decimal('117234'))
        self.assertEqual(price('117234.5', rounding=ROUND_DOWN), Decimal('117234'))
        self.assertEqual(price('117234.5', rounding=ROUND_UP), Decimal('117235'))
        self.assertEqual(size('0.1239'), Decimal('0.123'))
        self.assertIsInstance(price('0.123456'), Decimal)
        self.assertIsInstance(size('0.1239'), Decimal)
        spot_namespace['base_dec'] = 0
        self.assertEqual(price('0.00000123456'), Decimal('0.00000123'))

    def test_spot_directional_bounds_and_venue_precision(self):
        bound = spot_namespace['bounded_px_spot']
        for base_dec in (0, 2, 5):
            spot_namespace['base_dec'] = base_dec
            for reference in ('0.123456', '1.234567', '99.9999', '3000.06', '99999.9', '117234.5'):
                for slippage in ('0', '0.002', '0.05'):
                    for buy in (True, False):
                        with self.subTest(base_dec=base_dec, reference=reference, slippage=slippage, buy=buy):
                            actual = bound(reference, slippage, buy)
                            approved = Decimal(reference) * (1 + Decimal(slippage) if buy else 1 - Decimal(slippage))
                            self.assertTrue(actual <= approved if buy else actual >= approved)
                            self.assertGreater(actual, 0)
                            # SDK 0.24.0 serializes numeric order fields at eight decimal places.
                            encoded = Decimal(format(float(actual), '.8f'))
                            self.assertEqual(encoded, actual)
                            self.assertTrue(encoded <= approved if buy else encoded >= approved)
                            if actual != actual.to_integral_value():
                                self.assertLessEqual(len(actual.normalize().as_tuple().digits), 5)
                                self.assertGreaterEqual(actual.normalize().as_tuple().exponent, -(8 - base_dec))

    def test_spot_invalid_values_fail_before_sdk(self):
        spot_namespace['base_dec'] = 3
        for helper in ('round_px_spot', 'round_sz_spot'):
            for invalid in ('NaN', 'Infinity', '-Infinity', '0', '-1', '0.0000000001'):
                with self.subTest(helper=helper, value=invalid), self.assertRaises(ValueError):
                    spot_namespace[helper](invalid)
        for invalid in ('NaN', 'Infinity', '-Infinity', '0', '-1'):
            with self.subTest(reference=invalid), self.assertRaises(ValueError):
                spot_namespace['bounded_px_spot'](invalid, '0.01', True)
        for invalid in ('NaN', 'Infinity', '-Infinity', '-0.1', '1', '2'):
            with self.subTest(slippage=invalid), self.assertRaises(ValueError):
                spot_namespace['bounded_px_spot']('0.1234', invalid, True)


# Seeded generated inputs for the properties below. A failure prints its case, and the
# fixed seed regenerates the same cases on every run.
SEED = 20261117
CASES = 1500
MODES = (ROUND_DOWN, ROUND_UP, ROUND_HALF_UP)
generated_decimals = {f'D{places}': places for places in range(7)}
generated = dict(namespace, SZ_DECIMALS=generated_decimals)
exec(compile(helpers, '<published order helpers>', 'exec'), generated)
generated_spot = dict(spot_namespace)
exec(compile(spot_helpers, '<published spot helpers>', 'exec'), generated_spot)


def random_decimal(rng, low=-6, high=6):
    """One to nine significant digits with the leading digit between 1e-6 and 1e6."""
    digits = rng.randint(1, 10 ** rng.randint(1, 9) - 1)
    return Decimal(digits).scaleb(rng.randint(low, high) - len(str(digits)) + 1)


def random_slippage(rng):
    return Decimal(0) if rng.random() < 0.2 else Decimal(rng.randint(1, 9999)) / Decimal(10000)


def price_tick(value, max_decimals):
    """The venue grid at this price: five significant figures, capped decimals, whole numbers allowed."""
    return Decimal(1).scaleb(min(0, max(value.adjusted() - 4, -max_decimals)))


def sdk_wire(value):
    """SDK 0.24.0 float_to_wire: eight decimals, refusing a value that rounding would change."""
    rounded = f'{float(value):.8f}'
    if abs(float(rounded) - float(value)) >= 1e-12:
        raise ValueError(rounded)
    return Decimal(rounded)


class GeneratedOrderRoundingTest(unittest.TestCase):
    def assert_on_grid(self, price, max_decimals, case):
        self.assertGreater(price, 0, case)
        if price != price.to_integral_value():
            shape = price.normalize().as_tuple()
            self.assertLessEqual(len(shape.digits), 5, case)
            self.assertGreaterEqual(shape.exponent, -max_decimals, case)

    def test_perp_bound_holds_stays_within_one_tick_and_survives_the_wire(self):
        rng = random.Random(SEED)
        bound_px, round_px = generated['bounded_px'], generated['round_px']
        accepted = 0
        for index in range(CASES):
            coin = rng.choice(sorted(generated_decimals))
            max_decimals = 6 - generated_decimals[coin]
            reference, slippage = random_decimal(rng), random_slippage(rng)
            for buy in (True, False):
                case = f'seed={SEED} case={index} {coin} reference={reference} slippage={slippage} buy={buy}'
                approved = reference * (1 + slippage if buy else 1 - slippage)
                tick = price_tick(approved, max_decimals)
                try:
                    sent = bound_px(coin, str(reference), str(slippage), buy)
                except ValueError:
                    # Only a buy whose ceiling sits under the first tick has no price to send.
                    self.assertTrue(buy and approved < tick, case)
                    continue
                accepted += 1
                price = Decimal(str(sent))
                self.assertTrue(price <= approved if buy else price >= approved, case)
                self.assertLess(abs(price - approved), tick, case)
                self.assert_on_grid(price, max_decimals, case)
                self.assertEqual(sdk_wire(sent), price, case)
                for mode in MODES:
                    self.assertEqual(round_px(coin, sent, rounding=mode), sent, f'{case} mode={mode}')
        self.assertGreater(accepted, CASES)

    def test_perp_nearest_price_is_within_half_a_tick(self):
        rng = random.Random(SEED + 1)
        for index in range(CASES):
            coin = rng.choice(sorted(generated_decimals))
            max_decimals = 6 - generated_decimals[coin]
            value = random_decimal(rng)
            case = f'seed={SEED + 1} case={index} {coin} price={value}'
            tick = price_tick(value, max_decimals)
            try:
                price = Decimal(str(generated['round_px'](coin, str(value))))
            except ValueError:
                self.assertLess(value, tick / 2, case)
                continue
            self.assertLessEqual(abs(price - value), tick / 2, case)
            self.assert_on_grid(price, max_decimals, case)

    def test_perp_size_rounds_down_by_less_than_one_lot(self):
        rng = random.Random(SEED + 2)
        for index in range(CASES):
            coin = rng.choice(sorted(generated_decimals))
            lot = Decimal(1).scaleb(-generated_decimals[coin])
            requested = random_decimal(rng, -7, 7)
            case = f'seed={SEED + 2} case={index} {coin} size={requested}'
            try:
                sent = generated['round_sz'](coin, str(requested))
            except ValueError:
                self.assertLess(requested, lot, case)
                continue
            size = Decimal(str(sent))
            self.assertLessEqual(size, requested, case)
            self.assertLess(requested - size, lot, case)
            self.assertEqual(size % lot, 0, case)
            self.assertEqual(generated['round_sz'](coin, sent), sent, case)

    def test_spot_bound_holds_stays_within_one_tick_and_survives_the_wire(self):
        rng = random.Random(SEED + 3)
        accepted = 0
        for index in range(CASES):
            base_dec = rng.randint(0, 8)
            generated_spot['base_dec'] = base_dec
            max_decimals = 8 - base_dec
            reference, slippage = random_decimal(rng), random_slippage(rng)
            for buy in (True, False):
                case = f'seed={SEED + 3} case={index} base_dec={base_dec} reference={reference} slippage={slippage} buy={buy}'
                approved = reference * (1 + slippage if buy else 1 - slippage)
                tick = price_tick(approved, max_decimals)
                try:
                    price = generated_spot['bounded_px_spot'](str(reference), str(slippage), buy)
                except ValueError:
                    self.assertTrue(buy and approved < tick, case)
                    continue
                accepted += 1
                self.assertTrue(price <= approved if buy else price >= approved, case)
                self.assertLess(abs(price - approved), tick, case)
                self.assert_on_grid(price, max_decimals, case)
                self.assertEqual(sdk_wire(float(price)), price, case)
                for mode in MODES:
                    self.assertEqual(generated_spot['round_px_spot'](price, rounding=mode), price, f'{case} mode={mode}')
            requested = random_decimal(rng, -7, 7)
            lot = Decimal(1).scaleb(-base_dec)
            case = f'seed={SEED + 3} case={index} base_dec={base_dec} size={requested}'
            try:
                size = generated_spot['round_sz_spot'](str(requested))
            except ValueError:
                self.assertLess(requested, lot, case)
                continue
            self.assertLessEqual(size, requested, case)
            self.assertLess(requested - size, lot, case)
            self.assertEqual(size % lot, 0, case)
            # A float holds about sixteen digits, so eight wire decimals are exact only
            # below ten million units; above that the published snippet's own assert
            # (wire string equals the approved size) is what stops a changed size.
            if size < 10 ** 7:
                self.assertEqual(sdk_wire(float(size)), size, case)
        self.assertGreater(accepted, CASES)


if __name__ == '__main__':
    unittest.main()

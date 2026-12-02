#!/usr/bin/env python3
"""Preflight or apply an explicitly selected batch of FactGrid ATF pages."""
import argparse
import csv
import difflib
import fcntl
import getpass
import hashlib
import html.parser
import http.cookiejar
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile

API = 'https://database.factgrid.de/w/api.php'
PILOT = 'Q1359018'
REFERENCE = 'Q499899'
SUMMARY = 'Add credited Old Assyrian transliteration and source ATF'
PACKAGE = Path(__file__).resolve().parent


class FactGridHTTPError(RuntimeError):
    def __init__(self, status, retry_after):
        super().__init__(f'HTTP {status}. Retry-After: {retry_after or "unspecified"}')
        self.status = status
        self.retry_after = retry_after

    @property
    def retryable(self):
        return self.status in (502, 504) and self.retry_after is None


class InvalidAPIResponse(RuntimeError):
    pass


class FactGrid:
    def __init__(self, interval):
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.interval = interval
        self.last_write = -math.inf

    def call(self, action, *, post=False, write=False, **params):
        if write:
            time.sleep(max(0, self.last_write + self.interval - time.monotonic()))
            self.last_write = time.monotonic()
            params.update({'assert': 'user', 'maxlag': 5, 'token': self.csrf})
        fields = urllib.parse.urlencode(dict(action=action, format='json', formatversion=2, **params))
        request = urllib.request.Request(
            API if post else API + '?' + fields,
            data=fields.encode() if post else None,
            headers={'User-Agent': 'Old-Assyrian-ATF/1.0 (FactGrid contributor batch)'},
        )
        retry_delays = (0, 3, 8) if action in {'query', 'wbgetentities', 'parse'} and not write else (0,)
        for attempt, delay in enumerate(retry_delays):
            if delay:
                print(f'Retrying FactGrid {action} after a transient request failure', file=sys.stderr, flush=True)
                time.sleep(delay)
            try:
                with self.opener.open(request, timeout=60) as response:
                    result = json.load(response)
                    if not isinstance(result, dict):
                        raise InvalidAPIResponse(f'FactGrid {action} returned a non-object JSON response')
                break
            except (json.JSONDecodeError, UnicodeError, InvalidAPIResponse):
                if attempt == len(retry_delays) - 1:
                    raise InvalidAPIResponse(f'FactGrid {action} returned an invalid JSON response') from None
            except urllib.error.HTTPError as exc:
                retry_after = exc.headers.get('Retry-After')
                error = FactGridHTTPError(exc.code, retry_after)
                if not error.retryable or attempt == len(retry_delays) - 1:
                    raise error from None
            except (TimeoutError, urllib.error.URLError) as exc:
                if 'timed out' not in str(exc).lower() or attempt == len(retry_delays) - 1:
                    raise
        if 'error' in result:
            error = result['error']
            raise RuntimeError(f"{error['code']}: {error.get('info', '')}")
        return result

    def login(self, user):
        token = self.call('query', meta='tokens', type='login')['query']['tokens']['logintoken']
        password = os.environ.get('FG_PASS') or getpass.getpass('FactGrid password: ')
        try:
            result = self.call('login', post=True, lgname=user, lgpassword=password, lgtoken=token)
        except RuntimeError as exc:
            raise RuntimeError(str(exc).replace(password, '[redacted]') if password else str(exc)) from None
        if result['login']['result'] != 'Success':
            raise RuntimeError('FactGrid login failed')
        self.csrf = self.call('query', meta='tokens', **{'assert': 'user'})['query']['tokens']['csrftoken']

    def page(self, qid):
        query = self.call('query', titles=f'D-{qid}', prop='revisions',
                          rvprop='ids|content', rvslots='main', redirects=1)['query']
        page, = query['pages']
        if query.get('redirects') or page['title'] != f'D-{qid}':
            return 'redirect', None, None
        if page.get('missing'):
            return 'missing', None, None
        rev = page['revisions'][0]
        return 'exists', rev['revid'], rev['slots']['main']['content']

    def item(self, qid):
        result = self.call('wbgetentities', ids=qid, props='info|claims', redirects='yes')
        entity = result['entities'].get(qid, {})
        if result.get('redirects') or entity.get('id') != qid or entity.get('missing'):
            raise RuntimeError(f'{qid} missing or redirected')
        claims = entity.get('claims') or {}
        if not entity.get('lastrevid'):
            raise RuntimeError(f'{qid} has no usable base revision')
        return entity['lastrevid'], claims

    def presave_wikitext(self, qid, wiki):
        result = self.call('parse', post=True, title=f'D-{qid}', text=wiki,
                           contentmodel='wikitext', prop='wikitext', onlypst=1)
        return result['parse']['wikitext']

    def preview(self, qid, wiki, source, reading, source_url):
        result = self.call('parse', post=True, title=f'D-{qid}', text=wiki,
                           contentmodel='wikitext', prop='text')
        rendered = Preview()
        parsed = result['parse']['text']
        rendered.feed(parsed)
        raw = normalize_atf_line_endings(''.join(rendered.atf))
        expected = normalize_atf_line_endings(source.decode('utf-8'))
        if raw not in {expected, '\n' + expected, expected + '\n'} and expected not in {
            '\n' + raw, raw + '\n'
        }:
            delta = list(difflib.unified_diff(expected.splitlines(keepends=True), raw.splitlines(keepends=True)))
            detail = repr(''.join(delta[2:])[:400])
            raise PreviewMismatch(f'MediaWiki preview changed the verbatim ATF: {detail}')
        lines = [line.rstrip() for line in ''.join(rendered.transcript).strip('\n').split('\n')]
        expected_lines = [line.rstrip() for line in reading.split('\n')]
        if lines != expected_lines:
            # MediaWiki may insert a nonbreaking space before punctuation in displayed lines.
            display_lines = [re.sub(r'\u00a0(?=[?!:;])', ' ', line) for line in lines]
            if display_lines != expected_lines:
                delta = list(difflib.unified_diff(expected_lines, lines, lineterm=''))
                detail = repr('\n'.join(delta[2:])[:400])
                raise PreviewMismatch(f'MediaWiki preview changed reading text, labels or line breaks: {detail}')
        if not any(urllib.parse.unquote(href).endswith('/Item:' + qid) for href in rendered.links):
            raise PreviewMismatch('MediaWiki preview is missing the metadata backlink')
        if source_url not in rendered.links:
            raise PreviewMismatch('MediaWiki preview is missing the credited source URL')
        return parsed


class PreviewMismatch(RuntimeError):
    pass


def normalize_atf_line_endings(text):
    return text.replace('\r\n', '\n').replace('\r', '\n')


class Preview(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active = None
        self.atf = []
        self.transcript = []
        self.links = []
        self.after_break = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id') == 'atf' and tag == 'pre':
            self.active = (tag, self.atf)
        elif attrs.get('id') == 'transliteration':
            self.active = (tag, self.transcript)
        elif tag == 'a' and 'href' in attrs:
            self.links.append(attrs['href'])
        elif tag == 'br' and self.active:
            self.active[1].append('\n')
            self.after_break = True

    def handle_endtag(self, tag):
        if self.active and tag == self.active[0]:
            self.active = None

    def handle_data(self, data):
        if self.active:
            if self.after_break:
                data = data.removeprefix('\n')
                self.after_break = False
            self.active[1].append(data)


def same_wikitext(left, right):
    return left.rstrip('\n') == right.rstrip('\n')


def inspect(client, row, wiki, log=None):
    qid, url = row['factgrid_qid'], row['canonical_url']
    state, page_rev, current = client.page(qid)
    item_rev, claims = client.item(qid)
    values = []
    matching = []
    for claim in claims.get('P251', []):
        snak = claim['mainsnak']
        value = snak.get('datavalue', {}).get('value')
        values.append(value if isinstance(value, str) else snak.get('snaktype'))
        if value in (url, url + '#Transcript'):
            matching.append(claim['id'])
    reason = ''
    matched_wiki = None
    if state == 'exists':
        if same_wikitext(current, wiki):
            matched_wiki = current
        elif qid != REFERENCE:
            presave = client.presave_wikitext(qid, wiki)
            if same_wikitext(current, presave):
                matched_wiki = current
            elif log is not None:
                prefix = log.parent / f'D-{qid}-revision-{page_rev}'
                prefix.with_suffix('.wiki').write_bytes(current.encode('utf-8'))
                delta = difflib.unified_diff(presave.splitlines(keepends=True), current.splitlines(keepends=True),
                                             fromfile='expected-after-save', tofile='saved-revision')
                prefix.with_suffix('.diff').write_bytes(''.join(delta).encode('utf-8'))
    if state == 'redirect':
        reason = 'Document page redirects'
    elif state == 'exists' and matched_wiki is None:
        reason = 'Existing wikitext differs; compare the edition and prepare a revision-based diff if needed'
    elif len(matching) > 1:
        reason = 'More than one equivalent P251 statement'
    expected_ids = {'P692': row['expected_p692'], 'P1085': row['expected_p1085']}
    external_ids = {}
    pending_claims = {} if matching else {'P251': url}
    for prop, expected in expected_ids.items():
        statements = []
        for claim in claims.get(prop, []):
            snak = claim['mainsnak']
            value = snak.get('datavalue', {}).get('value', snak.get('snaktype'))
            statements.append(dict(value=value, guid=claim['id'], rank=claim.get('rank', 'normal')))
        external_ids[prop] = dict(expected=expected or None, current=statements)
        if not expected:
            continue
        usable = [statement for statement in statements if statement['value'] == expected
                  and statement['rank'] != 'deprecated']
        if any(statement['value'] != expected and statement['rank'] != 'deprecated'
               for statement in statements) or (statements and not usable):
            reason = reason or f'Existing {prop} requires review before adding {expected}'
        elif not usable:
            pending_claims[prop] = expected
    if reason:
        action = 'review'
    elif state == 'missing':
        action = 'create page' if matching else 'create page and link'
    else:
        action = ('link existing page' if 'P251' in pending_claims else 'add external IDs'
                  if pending_claims else 'complete')
    return dict(action=action, reason=reason, page_state=state, page_revision=page_rev, item_revision=item_rev,
                current_p251_values=values, claim_guids=matching, external_ids=external_ids,
                pending_claims=pending_claims), matched_wiki


def load_payload(bundle, row):
    qid = row['factgrid_qid']
    cdli = row.get('expected_p692', '')
    oare = row.get('expected_p1085', '')
    if not re.fullmatch(r'P[0-9]{6}', cdli) or cdli != row['catalog_cdli_ids'] or cdli != row['atf_id']:
        raise RuntimeError('Expected P692 is missing or disagrees with the ATF catalog identity')
    if oare and not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', oare):
        raise RuntimeError('Expected P1085 is not an OARE UUID')
    source = bundle.read(f'{qid}/source.atf')
    if hashlib.sha256(source).hexdigest() != row['atf_sha256']:
        raise RuntimeError('Payload ATF checksum differs from the ledger')
    return bundle.read(f'{qid}/page.wiki').decode(), source, bundle.read(f'{qid}/reading.txt').decode()


def process(client, row, payload, args):
    qid = row['factgrid_qid']
    wiki, source, reading = payload
    before, saved_wiki = inspect(client, row, wiki, args.log)
    checkpoint(args, row, before)
    if before['action'] in ('review', 'complete'):
        return before
    try:
        parsed = client.preview(qid, saved_wiki if saved_wiki is not None else wiki, source, reading, row['source_url'])
    except PreviewMismatch as exc:
        return dict(before, action='review', reason=str(exc))
    (args.log.parent / f'D-{qid}-parsed.html').write_text(parsed, encoding='utf-8')
    if not args.apply:
        return before
    current, saved_wiki = inspect(client, row, wiki, args.log)
    if current['action'] in ('review', 'complete'):
        return current
    if current['page_state'] == 'missing':
        result = client.call('edit', post=True, write=True, title=f'D-{qid}', text=wiki,
                             createonly=1, summary=SUMMARY)
        edit = result['edit']
        if edit.get('result') != 'Success' or edit.get('title') != f'D-{qid}':
            raise RuntimeError('Page creation result could not be verified')
        current, saved_wiki = inspect(client, row, wiki, args.log)
        checkpoint(args, row, current)
        if (current['page_revision'] != edit.get('newrevid') or current['page_state'] != 'exists'
                or current['action'] == 'review'):
            raise RuntimeError('Saved page or item state could not be verified')
        client.preview(qid, saved_wiki, source, reading, row['source_url'])
    for prop in ('P251', 'P692', 'P1085'):
        if prop not in current['pending_claims']:
            continue
        value = current['pending_claims'][prop]
        summary = (f'Link Old Assyrian ATF document page D-{qid}' if prop == 'P251'
                   else f'Add catalog identifier {prop} for Old Assyrian ATF document D-{qid}')
        client.call('wbcreateclaim', post=True, write=True, entity=qid, property=prop,
                    snaktype='value', value=json.dumps(value), baserevid=current['item_revision'],
                    summary=summary)
        current, saved_wiki = inspect(client, row, wiki, args.log)
        checkpoint(args, row, current)
        if current['action'] == 'review' or current['page_state'] != 'exists' or prop in current['pending_claims']:
            raise RuntimeError(f'Could not verify the saved {prop} statement and document page')
    if current['action'] != 'complete':
        raise RuntimeError('Could not verify the page, P251 and expected external IDs')
    return current


def process_with_network_recovery(client, row, payload, args):
    try:
        return process(client, row, payload, args)
    except (TimeoutError, urllib.error.URLError, FactGridHTTPError, InvalidAPIResponse) as exc:
        if isinstance(exc, FactGridHTTPError):
            retryable = exc.retryable
        else:
            retryable = isinstance(exc, InvalidAPIResponse) or 'timed out' in str(exc).lower()
        if not retryable:
            raise
        checkpoint(args, row, dict(action='retrying', reason=str(exc)))
        time.sleep(8)
        return process(client, row, payload, args)


def payload_fingerprint(row, wiki):
    inputs = [wiki, row['atf_sha256'], row['canonical_url'], row['expected_p692'], row['expected_p1085']]
    return hashlib.sha256(json.dumps(inputs).encode('utf-8')).hexdigest()


def completed_payloads(log):
    completed = {}
    if not log.exists():
        return completed
    for line in log.read_text(encoding='utf-8').splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get('action') == 'complete' and event.get('payload_fingerprint'):
            completed[event['qid']] = event['payload_fingerprint']
        elif event.get('action') in ('review', 'stopped'):
            completed.pop(event.get('qid'), None)
    return completed


def checkpoint(args, row, state):
    record = dict(qid=row['factgrid_qid'], atf_sha256=row['atf_sha256'], **state)
    print(json.dumps(record, ensure_ascii=False), flush=True)
    with args.log.open('a', encoding='utf-8') as log:
        log.write(json.dumps(record, ensure_ascii=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('qids', nargs='*', help='Explicit, ordered QIDs for this run')
    parser.add_argument('--all-candidates', action='store_true', help='Run every candidate in the ledger')
    parser.add_argument('--apply', action='store_true', help='Submit edits after live checks')
    parser.add_argument('--interval', type=float, default=6, help='Minimum seconds between writes, 5–8 (default 6)')
    parser.add_argument('--login', action='store_true', help='Authenticate using the existing FactGrid credentials')
    parser.add_argument('--bot-user', default=os.environ.get('FG_USER') or os.environ.get('FACTGRID_BOT_USER'))
    parser.add_argument('--log', type=Path, default=Path('factgrid-atf-resume.jsonl'))
    args = parser.parse_args()
    if args.log.suffix != '.jsonl':
        parser.error('--log must end with .jsonl')
    if args.apply and not 5 <= args.interval <= 8:
        parser.error('--interval must be between 5 and 8 seconds')
    if args.all_candidates == bool(args.qids):
        parser.error('Supply explicit QIDs or --all-candidates')
    if len(set(args.qids)) != len(args.qids):
        parser.error('Supply each QID only once')
    with (PACKAGE / 'FactGrid-ATF-dry-run.tsv').open(encoding='utf-8', newline='') as ledger:
        rows = {r['factgrid_qid']: r for r in csv.DictReader(ledger, delimiter='\t')
                if r['action'] in ('candidate', 'comparison')}
    if args.all_candidates:
        args.qids = [qid for qid, row in rows.items() if row['action'] == 'candidate' and qid != PILOT]
        if not args.qids:
            parser.error('The ledger contains no remaining candidates')
    for qid in args.qids:
        if not re.fullmatch(r'Q[1-9][0-9]*', qid) or qid not in rows or (args.apply and qid == REFERENCE):
            parser.error(f'{qid} is outside the supported scope for this run')
    if args.apply and PILOT in args.qids and args.qids != [PILOT]:
        parser.error('Run the pilot by itself before applying a batch')
    args.log.parent.mkdir(parents=True, exist_ok=True)
    if args.all_candidates and args.apply:
        lock = args.log.with_suffix('.lock').open('a')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('A write run already holds this batch log') from None
    completed = completed_payloads(args.log) if args.all_candidates and args.apply else {}
    counts = {'complete': 0, 'resumed_complete': 0, 'review': 0, 'planned': 0}
    client = FactGrid(args.interval or 0)
    if args.login or args.apply or args.bot_user:
        client.login(args.bot_user or input('FactGrid username: ').strip())
    reference_state, reference_rev, reference_wiki = client.page(REFERENCE)
    _, reference_claims = client.item(REFERENCE)
    if reference_state != 'exists':
        raise RuntimeError('Live layout reference could not be retrieved')
    (args.log.parent / f'D-{REFERENCE}-live.wiki').write_bytes(reference_wiki.encode('utf-8'))
    print(json.dumps(dict(reference=REFERENCE, revision=reference_rev,
                          p251=reference_claims.get('P251', [])), ensure_ascii=False))
    with zipfile.ZipFile(PACKAGE / 'FactGrid-ATF-payloads.zip') as bundle:
        if args.apply and args.qids != [PILOT]:
            pilot_wiki, _, _ = load_payload(bundle, rows[PILOT])
            if inspect(client, rows[PILOT], pilot_wiki, args.log)[0]['action'] != 'complete':
                raise RuntimeError('Complete and verify the pilot before applying a batch')
        for qid in args.qids:
            row = rows[qid]
            try:
                payload = load_payload(bundle, row)
                fingerprint = payload_fingerprint(row, payload[0])
                if completed.get(qid) == fingerprint:
                    counts['resumed_complete'] += 1
                    continue
                result = process_with_network_recovery(client, row, payload, args)
            except (RuntimeError, ValueError, KeyError, OSError) as exc:
                checkpoint(args, row, dict(action='stopped', reason=str(exc)))
                raise SystemExit(2) from None
            checkpoint(args, row, dict(result, payload_fingerprint=fingerprint))
            key = result['action'] if result['action'] in ('complete', 'review') else 'planned'
            counts[key] += 1
            live_tsv = args.log.with_suffix('.tsv')
            fields = dict(row, existing_page_state=result['page_state'],
                          current_p251_values=json.dumps(result['current_p251_values']),
                          action=result['action'], reason=result['reason'],
                          page_revision=result['page_revision'], item_revision=result['item_revision'],
                          claim_guids=json.dumps(result['claim_guids']),
                          external_ids=json.dumps(result['external_ids']),
                          pending_claims=json.dumps(result['pending_claims']))
            header_needed = not live_tsv.exists() or not live_tsv.stat().st_size
            with live_tsv.open('a', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t')
                if header_needed:
                    writer.writeheader()
                writer.writerow(fields)
            if result['action'] == 'review' and args.apply and not args.all_candidates:
                raise SystemExit(2)
    if args.all_candidates:
        print(json.dumps(dict(mode='write' if args.apply else 'preflight', candidates=len(args.qids), **counts)),
              flush=True)


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, ValueError, KeyError, OSError) as exc:
        print(f'Stopped: {exc}', file=sys.stderr)
        sys.exit(2)

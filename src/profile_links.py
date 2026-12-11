from urllib.parse import parse_qs, quote, unquote, unquote_plus, urlsplit


REGIONS = {'euw': 'EUW', 'euw1': 'EUW', 'eune': 'EUNE', 'eun1': 'EUNE', 'eun': 'EUNE'}


def opgg_url(region, identifier):
    identifier = identifier.strip()
    if '#' in identifier:
        identifier = '-'.join(identifier.rsplit('#', 1))
    if '-' not in identifier or not identifier.rsplit('-', 1)[1]:
        return ''
    return f'https://op.gg/lol/summoners/{region.lower()}/{quote(identifier, safe="-")}'


def resolve(url):
    parsed = urlsplit(url)
    host = parsed.netloc.removeprefix('www.')
    segments = parsed.path.strip('/').split('/')
    if host == 'lolpros.gg' and segments[0] == 'player':
        return [url]
    for i, segment in enumerate(segments):
        region = REGIONS.get(segment.lower())
        if not region:
            continue
        if i and segments[i - 1] == 'multisearch':
            parameters = parse_qs(parsed.query)
            return [target for identifier in parameters.get('summoners', [''])[0].split(',')
                    if (target := opgg_url(region, identifier))]
        if i + 1 < len(segments):
            raw = segments[i + 1]
            identifier = unquote_plus(raw) if host in ('leagueofgraphs.com', 'op.gg') else unquote(raw)
            target = opgg_url(region, identifier)
            return [target] if target else []
    return []


def riot_id_from_opgg(url):
    parsed = urlsplit(url)
    path = parsed.path.strip('/').split('/')
    if parsed.hostname != 'op.gg' or len(path) != 4 or path[:2] != ['lol', 'summoners']:
        return None
    name, separator, tag = unquote(path[3]).rpartition('-')
    region = path[2].upper()
    if region in ('EUW', 'EUNE') and separator and name and tag:
        return region, name, tag
    return None

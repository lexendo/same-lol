TIERS = ['Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Master', 'Grandmaster', 'Challenger']
MASTER_BASE = 2800


def score(rank):
    if not rank or rank['tier'] not in TIERS:
        return None
    tier = TIERS.index(rank['tier'])
    lp = rank.get('lp')
    if tier < 7:
        return 400 * tier + 100 * (4 - rank['division']) + (lp or 0)
    return MASTER_BASE + lp if lp is not None else None

"""Condense the merged champion pages into role-specific draft recommendations."""

from collections import defaultdict


PANELS = ('counters', 'counteredBy', 'synergies')


def _form(position):
    return next((name for name in ('Shadow Assassin', 'Rhaast')
                 if position['label'].endswith(f'（{name}）')), '')


def draft_data(champions, tiers):
    roster = {}
    profiles = []
    by_role = defaultdict(list)
    for slug, champion in champions.items():
        roles = []
        for position in champion['positions']:
            role = position['role']
            if not role or not position.get('builds'):
                continue
            if role not in roles:
                roles.append(role)
            form = _form(position)
            profile = dict(slug=slug, role=role, form=form,
                           tiers={**tiers.get((slug, role), {}), **tiers.get((slug, role, form), {})})
            profile.update({panel: {} for panel in PANELS})
            profiles.append(profile)
            by_role[slug, role].append(profile)
        roster[slug] = dict(name=champion['name'], zh=champion['zh'], roles=roles)

    def add(slug, role, form, panel, target, sources):
        # Form-neutral jungle claims apply to both Kayn builds. A missing lane
        # never matches a build, even for a champion with only one known lane.
        for profile in by_role.get((slug, role), ()):
            if not form or profile['form'] == form:
                profile[panel].setdefault(target, set()).update(sources)

    for slug, champion in champions.items():
        for position in champion['positions']:
            role = position['role']
            form = _form(position)
            for panel in PANELS:
                for card in position.get(panel, ()):
                    sources = card.get('sources', ('fire',))
                    add(slug, role, form, panel, card['slug'], sources)
                    # Counters already include reverse placements on the site.
                    if panel == 'synergies':
                        target_role = card.get('linkRole', card['role'])
                        target_form = card.get('opponentForm') or (card.get('label') or '').partition('／')[2]
                        add(card['slug'], target_role, target_form, panel, slug, sources)

    for profile in profiles:
        for panel in PANELS:
            profile[panel] = {target: sorted(sources) for target, sources in profile[panel].items()}
    return {'champions': roster, 'profiles': profiles}

const normalize = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
const collator = new Intl.Collator('sk', {numeric:true, sensitivity:'base'});
const rankSwitch = document.querySelector('.rank-switch');
const tableSorts = [];
let mode = 'current';

function rankValue(entry) {
  return entry.dataset[`${mode}Rank`];
}

for (const panel of document.querySelectorAll('.panel')) {
  const table = panel.querySelector('.teams');
  if (!table) continue;
  const overview = panel.id === 'panel-all';
  const entries = Array.from(table.tBodies);
  const search = panel.querySelector('input[type=search]');
  const select = panel.querySelector('select');
  const direction = panel.querySelector('.direction');
  const headers = panel.querySelectorAll('[data-sort]');
  let key = select.value;
  let descending = true;
  for (const entry of entries) {
    const nicks = [...entry.querySelectorAll('.roster th[scope=row]')].map(cell => cell.textContent);
    entry.searchText = normalize([entry.dataset.name, entry.dataset.code, ...nicks].join(' '));
    const button = entry.querySelector('.expand');
    const roster = entry.querySelector('.roster');
    entry.querySelector('.line').addEventListener('click', () => {
      roster.hidden = !roster.hidden;
      entry.classList.toggle('open', !roster.hidden);
      button.setAttribute('aria-expanded', String(!roster.hidden));
    });
  }
  function sortRows() {
    entries.sort((a,b) => {
      const first = a.dataset, second = b.dataset;
      const firstRank = rankValue(a), secondRank = rankValue(b);
      if (key === 'rank' && (firstRank === '') !== (secondRank === '')) return firstRank === '' ? 1 : -1;
      let comparison;
      if (key === 'rank') comparison = Number(firstRank) - Number(secondRank);
      else if (key === 'known') comparison = first[`${mode}Known`] - second[`${mode}Known`];
      else if (['group','name'].includes(key)) comparison = collator.compare(first[key], second[key]);
      else comparison = Number(first[key]) - Number(second[key]);
      if (comparison) return descending ? -comparison : comparison;
      if (key === 'wins') return first.losses - second.losses || (overview ? 0 : first.place - second.place);
      if (key === 'losses') return second.wins - first.wins || (overview ? 0 : first.place - second.place);
      if (firstRank !== '' || secondRank !== '') {
        const byRank = (secondRank === '' ? -1 : Number(secondRank)) - (firstRank === '' ? -1 : Number(firstRank));
        if (byRank) return byRank;
      }
      return collator.compare(first.name, second.name);
    });
    entries.forEach((entry,index) => {
      table.append(entry);
      if (overview) entry.querySelector('.idx').textContent = index + 1;
    });
    for (const header of headers) {
      const order = descending ? 'descending' : 'ascending';
      header.parentElement.setAttribute('aria-sort', header.dataset.sort === key ? order : 'none');
    }
    direction.textContent = descending ? '↓' : '↑';
    select.value = key;
  }
  tableSorts.push(sortRows);
  function choose(column) {
    descending = column === key ? !descending : ['rank','wins','known'].includes(column);
    key = column;
    sortRows();
  }
  headers.forEach(button => button.addEventListener('click', () => choose(button.dataset.sort)));
  select.addEventListener('change', () => choose(select.value));
  direction.addEventListener('click', () => choose(key));
  search.addEventListener('input', () => {
    const query = normalize(search.value);
    let count = 0;
    for (const entry of entries) {
      entry.hidden = !entry.searchText.includes(query);
      if (!entry.hidden) count++;
    }
    panel.querySelector('.tools small').textContent = count;
    panel.querySelector('.empty').hidden = count > 0;
  });
}
rankSwitch.addEventListener('change', event => {
  mode = event.target.value;
  for (const item of document.querySelectorAll('[data-rank-mode]')) {
    item.hidden = item.dataset.rankMode !== mode;
  }
  const cards = document.querySelector('.cards');
  const order = `${mode}Order`;
  const ordered = [...cards.children].sort((a,b) => a.dataset[order] - b.dataset[order] || a.htmlFor.localeCompare(b.htmlFor));
  cards.append(...ordered);
  tableSorts.forEach(sort => sort());
});
for (const control of document.querySelectorAll('.control')) {
  control.addEventListener('change', () => window.scrollTo(0,0));
}
for (const link of document.querySelectorAll('.match-link')) {
  link.addEventListener('click', event => {
    const matches = document.querySelector(link.hash);
    event.preventDefault();
    matches.open = true;
    matches.querySelector('summary').focus({preventScroll: true});
    matches.scrollIntoView({block: 'start'});
  });
}
for (const card of document.querySelectorAll('.card')) {
  card.addEventListener('keydown', event => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      card.click();
      card.control.focus({preventScroll:true});
    }
  });
}

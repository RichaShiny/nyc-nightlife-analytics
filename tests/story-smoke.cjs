const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const story = fs.readFileSync('docs/midnight.html', 'utf8');
const elements = {};
function get(key) {
  return elements[key] ??= {value: 'All', parentElement: {style: {}}};
}
const context = vm.createContext({document: {querySelector: get, querySelectorAll: () => []}});
vm.runInContext(story.match(/<script>([\s\S]*?)<\/script>/)[1], context);
for (const year of ['All', '2019', '2020', '2021', '2022', '2023']) {
  get('#year').value = year;
  get('#year').onchange();
  for (let chapter = 1; chapter <= 4; chapter++) {
    const html = get('article').innerHTML;
    assert.ok(html.includes('0' + chapter + ' / 04'));
    assert.doesNotMatch(html + get('#exact').innerHTML, /NaN|undefined|Infinity/);
    assert.equal(get('#year').disabled, chapter === 3);
    if (chapter === 4 && year === '2019') assert.match(html, /\+20\.2%/);
    get('#next').onclick();
  }
}
console.log('Checked four story chapters across six year selections.');

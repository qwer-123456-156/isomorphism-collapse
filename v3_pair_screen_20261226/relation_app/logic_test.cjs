const assert = require('node:assert/strict');
const { classifyRelation, basisItems, VERDICTS } = require('./app.js');

const cases = [
  [{ sameIssue: 'yes', sameAngle: 'yes', stance: 'same' }, 'same_angle_paraphrase'],
  [{ sameIssue: 'yes', sameAngle: 'yes', stance: 'opposite' }, 'same_angle_conflict'],
  [{ sameIssue: 'yes', sameAngle: 'no', stance: null }, 'same_issue_different_angle'],
  [{ sameIssue: 'no', sameAngle: 'yes', stance: 'same' }, 'different_issue'],
  [{ sameIssue: 'unsure', sameAngle: 'yes', stance: 'same' }, 'uncertain'],
  [{ sameIssue: 'yes', sameAngle: 'unsure', stance: 'same' }, 'uncertain'],
  [{ sameIssue: 'yes', sameAngle: 'yes', stance: 'unsure' }, 'uncertain'],
  [{ sameIssue: 'yes', sameAngle: 'yes', stance: null }, 'uncertain'],
  [{}, 'uncertain']
];
for (const [ans, expected] of cases) {
  assert.equal(classifyRelation(ans), expected, JSON.stringify(ans));
}
for (const key of Object.values(cases.map(c => c[1]))) assert.ok(VERDICTS[key]);
assert.equal(basisItems({ sameIssue: 'yes', sameAngle: 'no', stance: 'same' }).length, 3);
assert.match(basisItems({ sameIssue: 'yes', sameAngle: 'no', stance: 'same' })[2], /不适用/);
console.log('logic_test: PASS', cases.length, 'classification cases;', Object.keys(VERDICTS).length, 'verdict definitions');

import {test} from 'node:test';
import assert from 'node:assert/strict';
import {shotSubjects,shotAction,explicitNumbers} from '../studio/web/styles/subjects.js';
const keys=text=>shotSubjects({narration:text}).map(x=>x.key);
test('subject recognition selects objects not action verbs',()=>{
  assert.deepEqual(keys('A spinning top rolls beside a gear.'),['top','gear']);
  assert.deepEqual(keys('A fish discovers a car.'),['fish','car']);
  assert.deepEqual(keys('The invisible policy surprised everybody.'),[]);
  assert.deepEqual(keys('She misses a second chance to spin.'),[]);
  assert.equal(shotAction({narration:'A spinning top rolls beside a gear.'}),'motion');
});
test('unknown subjects and script numbers are handled honestly',()=>{
  assert.deepEqual(explicitNumbers({narration:'It took 12 minutes and cost $5.'}),['12 minutes','$5']);
  assert.deepEqual(explicitNumbers({narration:'Many people liked the idea.'}),[]);
  assert.deepEqual(shotSubjects({narration:'She buys it.',props:[{type:'hat'}]}).map(x=>x.key),['hat']);
});

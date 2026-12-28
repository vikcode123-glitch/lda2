import {describe,it,expect} from 'vitest';
import {combinedDraft,localDate,toDraft,visibleRange,payload} from './helpers';
describe('record helpers',()=>{
  it('renders only visible rows plus buffer even with thousands of records',()=>{const r=visibleRange(10000,8400,504);expect(r.start).toBe(90);expect(r.end-r.start).toBeLessThanOrEqual(27);});
  it('preserves both versions for review',()=>{const mine={...toDraft(),content:'Mine'},theirs={...toDraft(),content:'Server'};expect(combinedDraft('notes',mine,theirs).content).toBe('Server\n\nMine');});
  it('serializes due date with UTC timezone',()=>{const d={...toDraft(),due:localDate('2026-12-28T10:00:00Z'),title:'Example'};expect(payload('tasks',d).due_date).toBe('2026-12-28T10:00:00.000Z');});
});

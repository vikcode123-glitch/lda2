import {describe,it,expect} from 'vitest';
import {rangeFor,weekStart,intersects,formatZone} from './dateTime';
describe('calendar date helpers',()=>{
 it('handles different week starts',()=>{const d=new Date(2026,11,30);expect(weekStart(d,1).getDay()).toBe(1);expect(weekStart(d,0).getDay()).toBe(0);expect(rangeFor(d,'month',1).days).toHaveLength(42)});
 it('shows overnight events on each affected local day',()=>{const a=new Date(2026,11,28,23),b=new Date(2026,11,29,2);expect(intersects(a.toISOString(),b.toISOString(),new Date(2026,11,28))).toBe(true);expect(intersects(a.toISOString(),b.toISOString(),new Date(2026,11,29))).toBe(true)});
 it('formats another time zone through Intl',()=>{expect(formatZone('2026-03-09T13:00:00Z','America/New_York')).toMatch(/9:00/)});
});

import {describe,it,expect} from 'vitest';
import {initial,transition,disconnected} from './chatState';
describe('chat stream state',()=>{
 it('preserves unusual text after disconnect without marking complete',()=>{let s=transition(initial(),{type:'start'});s=transition(s,{type:'chunk',content:'नमस्ते 😀 <script>'});expect(disconnected(s)).toMatchObject({phase:'dropped',text:'नमस्ते 😀 <script>'})});
 it('distinguishes approval and cancelled from completed',()=>{const s=transition(initial(),{type:'approval_required'});expect(s.phase).toBe('waiting_approval');expect(transition(s,{type:'done',status:'cancelled'}).phase).toBe('cancelled')});
 it('requires actual completion status',()=>{expect(transition(initial(),{type:'done'}).phase).toBe('dropped')});
});

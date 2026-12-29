import {describe,it,expect} from 'vitest';
import {connect,edit,fresh,initial} from './editorState';
describe('workflow editor',()=>{
 it('undoes and redoes without mutation',()=>{const original=fresh();const a=edit(initial(original),{type:'set',spec:{...original,name:'Changed'}});const b=edit(a,{type:'undo'});expect(b.present.name).toBe(original.name);expect(edit(b,{type:'redo'}).present.name).toBe('Changed');expect(original.name).toBe('New workflow')});
 it('replaces one branch and rejects invalid targets',()=>{const spec=fresh();expect(connect(spec,{source:'start',target:'end',branch:'next'}).edges).toHaveLength(1);expect(()=>connect(spec,{source:'end',target:'start',branch:'next'})).toThrow()});
});

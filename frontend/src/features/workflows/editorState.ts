import type {Branch,Edge,Kind,Spec} from './workflowApi';
export const defaults:Record<Kind,Record<string,unknown>>={trigger:{},end:{},assistant:{assistant:'tasks',tool:'list_tasks',args:{}},variable:{name:'value',value:'sample'},condition:{left:'$vars.value',equals:'sample'},loop:{assistant:'tasks',tool:'list_tasks',args:{},count:2},approval:{message:'Continue this workflow?'},subworkflow:{workflow_id:'',version:1}};
export const fresh=():Spec=>({name:'New workflow',nodes:[{id:'start',kind:'trigger',label:'Start',config:{}},{id:'end',kind:'end',label:'End',config:{}}],edges:[{source:'start',target:'end',branch:'next'}]});
export interface Editor{past:Spec[];present:Spec;future:Spec[]}
export type Action={type:'set';spec:Spec}|{type:'load';spec:Spec}|{type:'undo'}|{type:'redo'};
export function initial(spec:Spec):Editor{return {past:[],present:spec,future:[]}}
export function edit(state:Editor,action:Action):Editor{
 if(action.type==='load')return initial(action.spec);
 if(action.type==='undo'){if(!state.past.length)return state;return {past:state.past.slice(0,-1),present:state.past[state.past.length-1],future:[state.present,...state.future]}}
 if(action.type==='redo'){if(!state.future.length)return state;return {past:[...state.past,state.present],present:state.future[0],future:state.future.slice(1)}}
 if(JSON.stringify(state.present)===JSON.stringify(action.spec))return state;
 return {past:[...state.past.slice(-49),state.present],present:action.spec,future:[]};
}
export function connect(spec:Spec,edge:Edge):Spec{
 const from=spec.nodes.find(n=>n.id===edge.source),to=spec.nodes.find(n=>n.id===edge.target);
 if(!from||!to||from.kind==='end'||to.kind==='trigger'||from===to)throw Error('Invalid connection');
 const branches:Branch[]=from.kind==='condition'?['true','false']:['next'];
 if(!branches.includes(edge.branch))throw Error('Wrong branch for source');
 const edges=spec.edges.filter(e=>e.source!==edge.source||e.branch!==edge.branch);
 const todo=[edge.target],seen=new Set<string>();
 while(todo.length){const id=todo.pop()!;if(id===edge.source)throw Error('Cycle detected; use Loop');if(seen.has(id))continue;seen.add(id);todo.push(...edges.filter(e=>e.source===id).map(e=>e.target))}
 return {...spec,edges:[...edges,edge]};
}

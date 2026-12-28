import {Fragment} from 'react';
// Deliberately no HTML insertion, image loading, URL navigation or code execution.
function inline(text:string){return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((x,i)=>x.startsWith('**')&&x.endsWith('**')?<strong key={i}>{x.slice(2,-2)}</strong>:x.startsWith('`')&&x.endsWith('`')?<code key={i}>{x.slice(1,-1)}</code>:<Fragment key={i}>{x}</Fragment>)}
export function SafeText({text}:{text:string}){
 const lines=text.split('\n');const out=[];let i=0;
 while(i<lines.length){
  const line=lines[i],key=i;
  if(line.startsWith('```')){const code=[];i++;while(i<lines.length&&!lines[i].startsWith('```'))code.push(lines[i++]);if(i<lines.length)i++;out.push(<pre key={key}><code>{code.join('\n')}</code></pre>);continue}
  if(/^#{1,6} /.test(line)){out.push(<h3 key={key}>{inline(line.replace(/^#{1,6} /,''))}</h3>);i++;continue}
  if(/^[-*] /.test(line)){const items=[];while(i<lines.length&&/^[-*] /.test(lines[i]))items.push(<li key={i}>{inline(lines[i++].slice(2))}</li>);out.push(<ul key={key}>{items}</ul>);continue}
  if(/^\d+\. /.test(line)){const items=[];while(i<lines.length&&/^\d+\. /.test(lines[i]))items.push(<li key={i}>{inline(lines[i++].replace(/^\d+\. /,''))}</li>);out.push(<ol key={key}>{items}</ol>);continue}
  if(line.includes('|')&&/^\s*\|?\s*[-:]+\s*\|/.test(lines[i+1]??'')){
   const cells=(s:string)=>s.replace(/^\s*\||\|\s*$/g,'').split('|');const heads=cells(line);i+=2;const rows=[];while(i<lines.length&&lines[i].includes('|'))rows.push(<tr key={i}>{cells(lines[i++]).map((c,j)=><td key={j}>{inline(c)}</td>)}</tr>);out.push(<div key={key} style={{overflow:'auto'}}><table><thead><tr>{heads.map((c,j)=><th key={j}>{inline(c)}</th>)}</tr></thead><tbody>{rows}</tbody></table></div>);continue;
  }
  out.push(<p key={key}>{inline(line)}</p>);i++;
 }
 return <>{out}</>
}

import type { CSSProperties } from 'react';
import styles from './Icon.module.scss';
export const asset = (path:string) => import.meta.env.BASE_URL + 'Lumi_Assets/' + path;
export function Icon({name}:{name:string}) {
  return <span aria-hidden="true" className={styles.icon} style={{'--icon':`url("${asset('icons/'+name+'.svg')}")`} as CSSProperties}/>;
}

import {canTransition} from './admin-core.mjs';
import {paymentSummary} from './payment-core.mjs';
export function applyEvent(project,event){
 if(!project||!event||typeof event.id!=='string'||!event.id.trim()||event.projectId!==project.id)throw new Error('Invalid event');
 const ids=project.eventIds||[];
 if(ids.includes(event.id))throw new Error('Duplicate event');
 let next={...project,eventIds:[...ids,event.id]};
 if(event.type==='project.transition'){
 if(!canTransition(project.status,event.to))throw new Error('Invalid transition');
 next.status=event.to;
 }else if(event.type==='finance.record'){
 if(!['accepted','in_progress','review','delivered','closed'].includes(project.status))throw new Error('Project not accepted');
 next.financialEvents=[...(project.financialEvents||[]),{id:event.id,type:event.kind,amount:event.amount}];
 next.finance=paymentSummary(project.total,next.financialEvents);
 }else throw new Error('Unknown event');
 return next;
}

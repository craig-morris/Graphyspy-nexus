import { useEffect, useState } from 'react';
import { Activity, ClipboardList, LogOut, Plus, RefreshCw, ShieldCheck } from 'lucide-react';

type Job = { id:number; title:string; scope:string; status:string; notes:string; created_at?:string };
type ConnectorStatus = { state:string; message:string; checked_at:string };
type TeamUser = { id:number; username:string; role:string; is_active:boolean; created_at?:string };
type AuditEvent = { id:number; username:string; action:string; object_type:string; object_id:string; created_at:string };
type UserSession = { id:number; current:boolean; created_at:string; expires_at:string };
type BackgroundTask = { id:number; task_type:string; status:string; attempts:number; created_at:string; result?:string; last_error?:string };
const JOB_STATUSES = ['draft','approved','running','completed','cancelled'];
const STATUS_LABEL:Record<string,string> = { draft:'Draft', approved:'Approved', running:'In progress', completed:'Completed', cancelled:'Cancelled' };
const API = import.meta.env.VITE_API_BASE || '';

export default function App() {
  const [currentPassword,setCurrentPassword] = useState(''); const [passwordChangeNew,setPasswordChangeNew] = useState(''); const [confirmPassword,setConfirmPassword] = useState('');
  const [auditEvents,setAuditEvents] = useState<AuditEvent[]>([]); const [auditOffset,setAuditOffset] = useState(0); const [auditOpen,setAuditOpen] = useState(false);
  const [mySessions,setMySessions] = useState<UserSession[]>([]); const [user,setUser] = useState(''); const [userRole,setUserRole] = useState(''); const [csrf,setCsrf] = useState('');
  const [jobs,setJobs] = useState<Job[]>([]); const [jobFilter,setJobFilter] = useState('all');
  const [teamUsers,setTeamUsers] = useState<TeamUser[]>([]); const [teamOpen,setTeamOpen] = useState(false); const [newUsername,setNewUsername] = useState(''); const [newPassword,setNewPassword] = useState(''); const [newRole,setNewRole] = useState('operator');
  const [username,setUsername] = useState(''); const [password,setPassword] = useState(''); const [error,setError] = useState('');
  const [graphSpy,setGraphSpy] = useState<ConnectorStatus|null>(null); const [graphSpyLoading,setGraphSpyLoading] = useState(false);
  const [backgroundTasks,setBackgroundTasks] = useState<BackgroundTask[]>([]); const [taskLoading,setTaskLoading] = useState(false);
  const [title,setTitle] = useState(''); const [scope,setScope] = useState(''); const [notes,setNotes] = useState(''); const [showCreate,setShowCreate] = useState(false);

  async function api(path:string, options:RequestInit={}) {
    const r=await fetch(API+path,{...options,credentials:'include',headers:{'Content-Type':'application/json',...(csrf?{'X-CSRF-Token':csrf}:{}),...(options.headers||{})}});
    if(!r.ok) throw new Error((await r.json().catch(()=>({detail:'Request failed'}))).detail||'Request failed');
    return r.status===204?null:r.json();
  }
  async function loadUsers() { setTeamUsers(await api('/api/admin/users')); }
  async function loadAudit(offset=0) { const rows=await api('/api/audit?limit=100&offset='+offset); setAuditEvents(rows); setAuditOffset(offset); }
  async function loadSessions() { setMySessions(await api('/api/auth/sessions')); }
  async function loadTasks() { setBackgroundTasks(await api('/api/tasks')); }
  async function changePassword(e:React.FormEvent) {
    e.preventDefault(); setError('');
    if(passwordChangeNew!==confirmPassword){setError('New passwords do not match.');return;}
    try { const result=await api('/api/auth/password',{method:'POST',body:JSON.stringify({current_password:currentPassword,new_password:passwordChangeNew})}); setCsrf(result.csrf_token); setCurrentPassword('');setPasswordChangeNew('');setConfirmPassword(''); await loadSessions(); setError('Password changed. Other active sessions have been revoked.'); }
    catch(err) {setError(err instanceof Error?err.message:'Could not change password')}
  }
  async function revokeEmployeeSessions(id:number) {
    try { const result=await api('/api/admin/users/'+id+'/revoke-sessions',{method:'POST'}); setError('Revoked '+result.revoked+' session(s).'); await loadAudit(); }
    catch(err) {setError(err instanceof Error?err.message:'Could not revoke sessions')}
  }
  async function revokeMySession(id:number,current:boolean) {
    try { await api('/api/auth/sessions/'+id,{method:'DELETE'}); if(current){setUser('');setUserRole('');setCsrf('');setJobs([]);setMySessions([]);setBackgroundTasks([]);} else {await loadSessions();} }
    catch(err) {setError(err instanceof Error?err.message:'Could not revoke session')}
  }
  async function createTeamUser(e:React.FormEvent) {
    e.preventDefault();
    try { await api('/api/admin/users',{method:'POST',body:JSON.stringify({username:newUsername,password:newPassword,role:newRole})}); setNewUsername('');setNewPassword('');setNewRole('operator'); await loadUsers(); }
    catch(err) {setError(err instanceof Error?err.message:'Could not create user')}
  }
  async function setUserActive(id:number,is_active:boolean) {
    try { await api('/api/admin/users/'+id+'/status',{method:'PATCH',body:JSON.stringify({is_active})}); await loadUsers(); }
    catch(err) {setError(err instanceof Error?err.message:'Could not update account')}
  }
  async function loadGraphSpy() {
    setGraphSpyLoading(true);
    try { setGraphSpy(await api('/api/integrations/graphspy/status')); }
    catch { setGraphSpy({state:'unavailable',message:'Connector status is unavailable.',checked_at:new Date().toISOString()}); }
    finally { setGraphSpyLoading(false); }
  }
  async function queueHealthCheck() {
    setTaskLoading(true); setError('');
    try { await api('/api/tasks/connector-health',{method:'POST'}); await loadTasks(); setError('GraphSpy health check queued. Refresh the task list to see its result.'); }
    catch(err) {setError(err instanceof Error?err.message:'Could not queue health check')}
    finally {setTaskLoading(false);}
  }
  async function updateJobStatus(id:number,status:string) {
    setError('');
    try { await api('/api/jobs/'+id,{method:'PATCH',body:JSON.stringify({status})}); setJobs(await api('/api/jobs')); }
    catch(err) {setError(err instanceof Error?err.message:'Could not update assessment status')}
  }
  async function load() {
    try {
      const me=await api('/api/auth/me'); setUser(me.username); setUserRole(me.role);
      const token=await api('/api/auth/csrf',{method:'POST'}); setCsrf(token.csrf_token);
      const data=await api('/api/jobs'); setJobs(data);
      if(me.role==='admin') await loadUsers();
      await loadSessions(); await loadGraphSpy(); await loadTasks();
    } catch { setUser(''); setUserRole(''); }
  }
  useEffect(()=>{load()},[]);
  async function login(e:React.FormEvent) {
    e.preventDefault(); setError('');
    try {
      const d=await api('/api/auth/login',{method:'POST',body:JSON.stringify({username,password})});
      setCsrf(d.csrf_token); setUser(d.username); setUserRole(d.role); setPassword('');
      const rows=await api('/api/jobs'); setJobs(rows);
      if(d.role==='admin') await loadUsers();
      await loadSessions(); await loadGraphSpy(); await loadTasks();
    } catch(err) {setError(err instanceof Error?err.message:'Login failed')}
  }
  async function create(e:React.FormEvent) {
    e.preventDefault();
    try { await api('/api/jobs',{method:'POST',body:JSON.stringify({title,scope,notes})}); setTitle('');setScope('');setNotes('');setShowCreate(false);setJobs(await api('/api/jobs')); }
    catch(err) {setError(err instanceof Error?err.message:'Could not create job')}
  }
  async function logout() {
    try { await api('/api/auth/logout',{method:'POST'}); }
    finally {setUser('');setUserRole('');setCsrf('');setJobs([]);setTeamUsers([]);setMySessions([]);setAuditEvents([]);setBackgroundTasks([])}
  }

  const filteredJobs = jobFilter==='all' ? jobs : jobs.filter(j=>j.status===jobFilter);
  const activeJobs = jobs.filter(j=>j.status==='approved'||j.status==='running').length;
  const completedJobs = jobs.filter(j=>j.status==='completed').length;
  const integrationLabel = graphSpy?.state || 'not checked';

  if(!user) return <main className="login"><div className="brand"><div className="logo"><ShieldCheck/></div><span>GRAPHSPY <b>NEXUS</b></span></div><section className="panel auth"><p className="eyebrow">SECURE OPERATIONS CONSOLE</p><h1>Sign in</h1><p className="muted">Access your authorized assessment workspace.</p><form onSubmit={login}><label>Username<input value={username} onChange={e=>setUsername(e.target.value)} autoComplete="username" required/></label><label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password" required/></label>{error&&<p className="error">{error}</p>}<button className="primary">Sign in</button></form><p className="hint">Administrator setup is performed once using the protected bootstrap API.</p></section></main>;

  return <div className="app">
    <aside>
      <div className="brand"><div className="logo"><ShieldCheck/></div><span>GRAPHSPY <b>NEXUS</b></span></div>
      <div className="nav active"><ClipboardList size={18}/> Assessments</div>
      {userRole==='admin'&&<><button className="nav nav-button" onClick={()=>setTeamOpen(!teamOpen)}><ShieldCheck size={18}/> Team access</button><button className="nav nav-button" onClick={async()=>{setAuditOpen(!auditOpen);if(!auditOpen)try{await loadAudit()}catch(err){setError(err instanceof Error?err.message:'Could not load audit log')}}}><ClipboardList size={18}/> Audit log</button></>}
      <div className="side-note"><ShieldCheck size={16}/><span>Authorized workflows only<br/><small>Execution is not enabled</small></span></div>
    </aside>
    <main className="content">
      <header><div><p className="eyebrow">WORKSPACE</p><h1>Assessment overview</h1><p className="muted">Manage approved assessment records and monitor the private engine connection.</p></div><button className="ghost" onClick={logout}><LogOut size={16}/> Sign out</button></header>
      {error&&<p className="error">{error}</p>}
      <div className="stats">
        <div className="stat"><span>ASSESSMENT RECORDS</span><strong>{jobs.length}</strong></div>
        <div className="stat"><span>ACTIVE RECORDS</span><strong>{activeJobs}</strong></div>
        <div className="stat"><span>COMPLETED RECORDS</span><strong>{completedJobs}</strong></div>
      </div>
      <section className="panel integration">
        <div><p className="eyebrow">PRIVATE ENGINE CONNECTION</p><h2>GraphSpy engine</h2><p className="muted">{graphSpy?.message || 'Connector status has not been checked.'}</p>{graphSpy?.checked_at&&<small>Last checked: {new Date(graphSpy.checked_at).toLocaleString()}</small>}</div>
        <div className="integration-actions"><span className={'status '+(graphSpy?.state||'disabled')}>{integrationLabel}</span><button className="ghost" onClick={loadGraphSpy} disabled={graphSpyLoading}>{graphSpyLoading?'Checking…':'Check connection'}</button></div>
      </section>
      <section className="panel task-panel">
        <div className="task-heading"><div><p className="eyebrow">BACKGROUND MONITORING</p><h2>Health-check tasks</h2><p className="muted">Queue a fixed, read-only GraphSpy availability check. No assessment is executed.</p></div><div className="actions"><button className="ghost" onClick={async()=>{try{await loadTasks()}catch(err){setError(err instanceof Error?err.message:'Could not refresh tasks')}}}><RefreshCw size={15}/> Refresh</button>{userRole!=='viewer'&&<button className="primary" onClick={queueHealthCheck} disabled={taskLoading}><Activity size={15}/>{taskLoading?'Queueing…':'Queue health check'}</button>}</div></div>
        <div className="task-list">{backgroundTasks.length===0?<div className="empty compact">No background tasks recorded.</div>:backgroundTasks.slice(0,8).map(task=><article className="task-row" key={task.id}><div><b>#{task.id} · {task.task_type==='connector_health_snapshot'?'GraphSpy health check':task.task_type}</b><p>Submitted {new Date(task.created_at).toLocaleString()} · Attempt {task.attempts}</p></div><span className={'status '+task.status}>{task.status}</span></article>)}</div>
      </section>
      <section className="section-head"><div><h2>Assessment records</h2><p className="muted">Create and track records for explicitly authorised scopes. Records do not execute scans.</p></div>{userRole!=='viewer'&&<button className="primary" onClick={()=>setShowCreate(!showCreate)}><Plus size={17}/> New assessment</button>}</section>
      {showCreate&&userRole!=='viewer'&&<form className="panel create" onSubmit={create}><label>Assessment title<input value={title} onChange={e=>setTitle(e.target.value)} minLength={3} maxLength={160} required/></label><label>Authorised scope<textarea value={scope} onChange={e=>setScope(e.target.value)} minLength={3} maxLength={500} required placeholder="Describe the approved tenant, environment, or scope"/></label><label>Notes<textarea value={notes} onChange={e=>setNotes(e.target.value)} maxLength={5000}/></label><div className="actions"><button type="button" className="ghost" onClick={()=>setShowCreate(false)}>Cancel</button><button className="primary">Save record</button></div></form>}
      <section className="panel table">
        <div className="table-title filter-title"><span>Assessment register · {filteredJobs.length} shown</span><label className="filter-label">Filter<select value={jobFilter} onChange={e=>setJobFilter(e.target.value)}><option value="all">All statuses</option>{JOB_STATUSES.map(status=><option key={status} value={status}>{STATUS_LABEL[status]}</option>)}</select></label></div>
        {filteredJobs.length===0?<div className="empty"><ClipboardList size={30}/><b>No matching assessments</b><span>{jobs.length?'Try another status filter.':'Create a record to organise authorised work.'}</span></div>:filteredJobs.map(j=><article className="job" key={j.id}><div className="job-main"><b>{j.title}</b><p>{j.scope}</p>{j.notes&&<small>{j.notes}</small>}</div><div className="job-controls"><span className={'status '+j.status}>{STATUS_LABEL[j.status]||j.status}</span>{userRole!=='viewer'&&<label className="status-control">Update status<select className="status-select" value={j.status} onChange={e=>updateJobStatus(j.id,e.target.value)}>{JOB_STATUSES.map(status=><option key={status} value={status}>{STATUS_LABEL[status]}</option>)}</select></label>}</div></article>)}
      </section>
      <section className="team-section"><div className="section-head"><div><h2>Account security</h2><p className="muted">Change your password. This signs out other active sessions.</p></div></div><form className="panel create" onSubmit={changePassword}><div className="team-form-grid"><label>Current password<input type="password" autoComplete="current-password" value={currentPassword} onChange={e=>setCurrentPassword(e.target.value)} required/></label><label>New password<input type="password" autoComplete="new-password" minLength={14} maxLength={256} value={passwordChangeNew} onChange={e=>setPasswordChangeNew(e.target.value)} required/></label><label>Confirm new password<input type="password" autoComplete="new-password" minLength={14} maxLength={256} value={confirmPassword} onChange={e=>setConfirmPassword(e.target.value)} required/></label><button className="primary">Change password</button></div></form></section>
      <section className="team-section"><div className="section-head"><div><h2>My active sessions</h2><p className="muted">Revoke sessions you no longer recognise or use.</p></div></div><section className="panel table">{mySessions.map(s=><article className="job" key={s.id}><div><b>{s.current?'This session':'Other session'}</b><p>Created {new Date(s.created_at).toLocaleString()} · Expires {new Date(s.expires_at).toLocaleString()}</p></div><button className="ghost" onClick={()=>revokeMySession(s.id,s.current)}>Revoke</button></article>)}{mySessions.length===0&&<div className="empty">No active sessions found.</div>}</section></section>
      {teamOpen&&userRole==='admin'&&<section className="team-section"><div className="section-head"><div><h2>Team access</h2><p className="muted">Create employee accounts and assign least-privilege roles.</p></div></div><form className="panel create" onSubmit={createTeamUser}><div className="team-form-grid"><label>Username<input value={newUsername} onChange={e=>setNewUsername(e.target.value)} minLength={3} maxLength={80} required/></label><label>Temporary password<input type="password" value={newPassword} onChange={e=>setNewPassword(e.target.value)} minLength={14} maxLength={256} required/></label><label>Role<select value={newRole} onChange={e=>setNewRole(e.target.value)}><option value="operator">Operator</option><option value="viewer">Read only</option><option value="admin">Administrator</option></select></label><button className="primary">Create account</button></div></form><section className="panel table"><div className="table-title">Employee accounts</div>{teamUsers.map(member=><article className="job" key={member.id}><div><b>{member.username}</b><p>{member.role} · {member.is_active?'Active':'Disabled'}</p></div><div className="actions"><button className="ghost" disabled={member.username===user} onClick={()=>revokeEmployeeSessions(member.id)}>Revoke sessions</button><button className="ghost" disabled={member.username===user} onClick={()=>setUserActive(member.id,!member.is_active)}>{member.is_active?'Disable account':'Enable account'}</button></div></article>)}</section></section>}
      {auditOpen&&userRole==='admin'&&<section className="team-section"><div className="section-head"><div><h2>Audit log</h2><p className="muted">Latest 100 administrative and operational events.</p></div><div className="actions"><button className="ghost" onClick={()=>loadAudit(auditOffset)}>Refresh</button><button className="ghost" disabled={auditOffset===0} onClick={()=>loadAudit(Math.max(0,auditOffset-100))}>Previous</button><button className="ghost" disabled={auditEvents.length<100} onClick={()=>loadAudit(auditOffset+100)}>Next</button></div></div><section className="panel table"><div className="table-title">Recorded events · {auditOffset+1}–{auditOffset+auditEvents.length}</div>{auditEvents.length===0?<div className="empty">No audit events recorded.</div>:auditEvents.map(event=><article className="job" key={event.id}><div><b>{event.action}</b><p>{event.username} · {event.object_type}{event.object_id?' #'+event.object_id:''}</p></div><small>{new Date(event.created_at).toLocaleString()}</small></article>)}</section></section>}
      <footer>GraphSpy Nexus · Separate control plane · Assessment records do not execute GraphSpy operations</footer>
    </main>
  </div>;
}

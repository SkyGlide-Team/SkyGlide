const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="local-control-token"]').content;
const stop = $("stop"), approve = $("approve"), deny = $("deny");
const state = $("state"), result = $("result"), proposal = $("proposal");
const identityFields = ["session_id", "task_id", "intent_revision", "plan_revision",
                        "action_id", "observation_id", "approval_id"];
let current = null, running = false, pollRunning = false, generation = 0;
async function request(path, body={}) {
  const response = await fetch("/control/"+path, {method:"POST",
    headers:{"Content-Type":"application/json","X-Local-Control":token},
    body:JSON.stringify(body),cache:"no-store"});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "control_failed");
  return data;
}
function showApproval(action) {
  current = action;
  proposal.hidden = !action;
  approve.disabled = !action?.can_approve || running;
  deny.disabled = !action || running;
  $("details").replaceChildren();
  if (!action) return;
  const fields = [["العملية", action.op], ["المجلد", action.folder_name || "غير متحقق"],
    ["المهارة", action.skill_id], ["النافذة", action.window_id],
    ["العنصر", action.target_element_id], ["الصلاحية حتى", action.expires_at]];
  for (const [key,value] of fields) {
    const dt=document.createElement("dt"), dd=document.createElement("dd");
    dt.textContent=key; dd.textContent=value; $("details").append(dt,dd);
  }
}
async function refresh() {
  if (running || pollRunning) return;
  pollRunning=true;
  const version=generation;
  try {
    const data=await request("status");
    if (version!==generation) return;
    state.textContent="حالة C: "+data.status+"   |   المراجعة: "+data.intent_revision
      +(data.requires_reconciliation?" · أثر قيد التحقق":"")+(data.faulted?" · خطأ في Host":"");
    stop.disabled=!!data.stop?.gate_closed && !data.requires_reconciliation;
    if (data.stop) result.textContent=data.stop.message;
    showApproval(data.approval);
  } catch(e) {
    if (version!==generation) return;
    state.textContent=e.message==="shared_event_host_not_bound" ?
      "لم يُربط EventHost الفعلي. لا يمكن تنفيذ أو إيقاف مهمة هنا." :
      "تعذر التحقق من حالة Host. لا تفترضي أن التنفيذ توقف.";
    showApproval(null);
  } finally {pollRunning=false;}
}
stop.addEventListener("click", async () => {
  generation++; running=true; stop.disabled=true; showApproval(null);
  result.textContent="جارٍ طلب إيقاف بوابة التنفيذ…";
  try {
    const data=await request("stop");
    result.textContent=data.message;
    stop.disabled=!!data.gate_closed;
  } catch (e) {
    result.textContent="تعذر تأكيد الإيقاف. أعيدي الضغط وتحققي من Host.";
    stop.disabled=false;
  } finally {running=false; void refresh();}
});
async function decide(approved) {
  if (!current || running || (approved && !current.can_approve)) return;
  const identity=Object.fromEntries(identityFields.map(key=>[key,current[key]]));
  const version=++generation;
  running=true; approve.disabled=true; deny.disabled=true;
  try {
    const data=await request("approval",{identity,approved});
    if (version===generation) result.textContent=data.accepted ?
      (approved?"قُبلت الموافقة لدى C؛ التنفيذ والحفظ لم يُؤكدا بعد.":"قُبل الرفض لدى C.") :
      "لم يقبل C القرار؛ راجعي الطلب الحالي.";
  } catch(e) {if(version===generation) result.textContent="لم تُقبل الموافقة؛ راجعي الطلب الحالي.";}
  finally {running=false; void refresh();}
}
approve.addEventListener("click",()=>void decide(true));
deny.addEventListener("click",()=>void decide(false));
void refresh(); setInterval(refresh, 500);

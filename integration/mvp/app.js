const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="local-control-token"]').content;
const fields = ["session_id","task_id","intent_revision","plan_revision","action_id","observation_id","approval_id"];
let view, editing=false, busy=false, polling=false, sequence=0, key="";
const show=(id,on)=>$(id).hidden=!on;
const put=(id,s)=>{if($(id).textContent!==s)$(id).textContent=s;};
const message=(s,bad=false)=>{put("result",s);$("result").classList.toggle("error",bad);};
const labels={succeeded:"اكتملت المهمة",cancelled:"توقفت المهمة",blocked:"تعذر التنفيذ",action_pending:"بانتظار القرار",
  grounding_intent:"بانتظار اعتماد الطلب",no_plan:"لم أجد هدفًا مطابقًا",idle:"جاهز",waiting_input:"بانتظار الطلب",in_flight:"جارٍ التنفيذ",
  open_organize:"فتح التنظيم",choose_add_folder:"إضافة مجلد",fill_name:"كتابة الاسم",save:"حفظ",more:"المزيد",
  name:"الاسم",rename:"إعادة تسمية",modify:"تصحيح",new:"طلب جديد",cancel:"إلغاء"};
async function request(op,b={}){
  const r=await fetch("/control/"+op,{method:"POST",headers:{"Content-Type":"application/json","X-Local-Control":token},
    body:JSON.stringify(b),cache:"no-store"});
  if(!r.ok)throw Error("refused");
  return r.json();
}
function voice(kind){$("voice")?.contentWindow.postMessage({kind},"http://127.0.0.1:8765");}
function silence(){voice("stop");$("media").replaceChildren();}
function render(v){
  view=v;
  const t=v.task,s=v.skills,folder=v.kind==="folder",active=!!t&&!v.revoked&&!t.stop&&!t.faulted;
  const open=active&&!["succeeded","cancelled","blocked"].includes(t.status);
  const learned=s.status==="reviewed", selectable=!v.kind&&!v.revoked;
  if(key!==v.id){key=v.id;editing=false;$("text").value=$("name").value="";$("consent").checked=false;}
  put("scope",(v.window?(folder?"Chrome · نافذة ":"Chrome · مختبر محلي ")+v.window:"لا توجد نافذة محددة")
    +" · التحكم "+(v.revoked?"مسحوب":active?"مصرّح":"غير مفعّل")+" · تسهيلات الاستخدام "+(v.permission.ax?"✓":"×")+" · تسجيل الشاشة "+(v.permission.screen?"✓":"×"));
  show("empty",selectable);show("folder",folder&&open);show("renaming",open&&!folder);
  show("candidateBox",active&&!editing&&t.candidate);show("approval",active&&!editing&&t.approval);
  put("candidate",t?.candidate?.text||"");
  const a=t?.approval;
  put("details",a?"حفظ المجلد · "+a.folder_name+(a.new_folder_name?" ← "+a.new_folder_name:""):"");
  put("state",t?(t.stop?.message||labels[t.status]||t.status)+" · المراجعة "+t.intent_revision:"بانتظار اختيار مهمة");
  put("disk",t?(t.verified?"تطابق التخزين":"لم يتأكد الأثر بعد")+" · مرات بدء الحفظ "+t.saves+" · "+(t.names.join("، ")||"لا مجلدات"):"");
  put("progress",t?.actions.map(([o,n,ok])=>(labels[o]||o)+" ("+n+")"+(ok?"":" ×")).join(" ← ")||"");
  $("history").replaceChildren(...(t?.history||[]).map(([n,o,name])=>{let li=document.createElement("li");li.textContent=(labels[o]||o)+" · "+name;return li;}));
  put("status",({available:"عرض بشري متاح للاستيراد",candidate:"بانتظار مراجعتك",reviewed:"معتمدة محليًا · "+s.alias,retired:"سُحب اعتماد هذه النسخة"})[s.status]);
  put("proof","NB20 · "+s.human.NB20.frames+" إطارًا\n"+s.steps.map(x=>labels[x]).join(" ← ")+"\nSHA256 "+s.human.NB20.video);
  put("pending",s.pending.join("\n"));
  const changed=$("alias").dataset.status!==s.status;
  if(changed){$("alias").value=s.alias;$("alias").dataset.status=s.status;}
  $("alias").disabled=!(learned||s.status==="candidate");
  show("import",s.status==="available");show("review",s.status==="candidate");show("learned",learned);show("revoke",learned);
  show("talk",active&&folder);show("arm",active&&v.audio);show("audio",!v.audio);
  if(!active||!v.audio||t.status==="cancelled")silence();
  for(const button of document.querySelectorAll("main button"))button.disabled=busy;
  $("audio").disabled=busy||!v.provider;
  put("audio",v.provider?"فتح لوحة الصوت":"الصوت يحتاج إلى مفتاح Gemini محلي");
  $("approve").disabled=busy||!a?.can_approve;
  $("cancel").disabled=busy||!t?.history.length;
  $("select").disabled=busy||!v.permission.ax;
  $("learned").disabled=busy||!selectable;
  $("record").disabled=busy||!active||!folder||v.audio||!v.permission.screen||!$("consent").checked||t.history.length>0;
  put("recorded",v.recording?v.recording.demonstration+" · "+v.recording.frames+" إطارًا":"");
}
async function refresh(){
  if(polling||busy)return;
  polling=true;const ticket=sequence;
  try{const v=await request("status");if(ticket===sequence)render(v);}
  catch{if(ticket===sequence){silence();message("تعذر التحقق من الجلسة. اضغطي STOP ولا تعيدي الحفظ.",true);$("approve").disabled=true;}}
  finally{polling=false;}
}
async function act(op,data={},note=""){
  if(!view||busy)return;
  busy=true;
  for(const button of document.querySelectorAll("main button"))button.disabled=true;
  const ticket=++sequence;message(note);
  try{
    await request(op,{id:view.id,...data});
    if(ticket!==sequence)return;
    if(["text","rename","arm","cancel"].includes(op))editing=false;
    if(op==="audio"){
      const frame=document.createElement("iframe");frame.id="voice";frame.title="Gemini Live";
      frame.sandbox="allow-scripts allow-same-origin";frame.allow="microphone http://127.0.0.1:8765; display-capture 'none'";
      frame.src="http://127.0.0.1:8765/";$("media").replaceChildren(frame);
    }
    if(op==="arm")voice("arm");
    if(op==="record")$("consent").checked=false;
    message(op==="arm"?"انتظري تأكيد جاهزية الدور.":"");
  }catch{if(ticket===sequence)message("لم يُقبل الطلب. تحققي من الصيغة والاسم والنافذة وصلاحية الموافقة.",true);}
  finally{busy=false;void refresh();}
}
for(const id of ["text","name"])$(id).oninput=()=>{
  if(editing||busy)return;
  editing=true;show("approval",false);show("candidateBox",false);
  void act("editing");
};
$("select").onclick=()=>act("select",{consent:true},"جارٍ فتح مفضلة تجريبية…");
$("reset").onclick=()=>{silence();void act("reset");};
$("send").onclick=()=>act("text",{text:$("text").value});
$("commit").onclick=()=>act("commit",{candidate:view.task.candidate.id},"جارٍ التركيز على نافذتك…");
$("cancel").onclick=()=>act("cancel");
for(const [id,approved] of [["approve",true],["deny",false]]){
  $(id).onclick=()=>{const a=view.task?.approval;if(a)void act("approval",{approved,identity:Object.fromEntries(fields.map(k=>[k,a[k]]))});};
}
for(const op of ["import","review","revoke"])$(op).onclick=()=>act(op,{consent:true,digest:view.skills.digest,alias:$("alias").value});
$("learned").onclick=()=>act("learned",{query:$("alias").value,consent:true},"جارٍ إعداد مجلدات المختبر المعزول…");
$("rename").onclick=()=>act("rename",{name:$("name").value});
$("consent").onchange=()=>{if(!$("consent").checked&&busy)$("stop").click();else void refresh();};
$("record").onclick=()=>act("record",{consent:$("consent").checked},"تسجيل محلي للنافذة المحددة فقط…");
$("audio").onclick=()=>act("audio",{consent:true});
$("arm").onclick=()=>act("arm");
async function end(op){
  ++sequence;const result=request(op);silence();
  try{await result;message(op==="stop"?"توقّف إرسال الأوامر. راجعي الأثر على القرص.":"أُغلقت الجلسة.");}
  catch{message("تعذّر تأكيد الإيقاف. تحققي من التطبيق.",true);}
  if(op==="stop")void refresh();else busy=true;
}
$("stop").onclick=()=>end("stop");$("exit").onclick=()=>end("shutdown");
window.addEventListener("keydown",e=>{if(e.key==="Escape")void end("stop");});
window.addEventListener("pagehide",()=>{silence();void fetch("/control/shutdown",{method:"POST",keepalive:true,
 headers:{"Content-Type":"application/json","X-Local-Control":token},body:"{}"});});
void refresh();setInterval(refresh,450);

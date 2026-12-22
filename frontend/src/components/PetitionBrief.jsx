import { useState } from "react";

const flexible = ["Petition", "Civil Application", "Bail Application","Written Statement","Counter Affidavit","Affidavit"];
export const usesBrief = type => [...flexible,"Police Custody Objections"].includes(type);

function Field({ title, hint, value, update, limit, rows = 2 }) {
  return <label className="block text-sm font-medium text-slate-800">
    {title}
    <textarea rows={rows} maxLength={limit} value={value || ""} placeholder={hint}
      onChange={event => update(event.target.value)}
      className="mt-1 block w-full resize-y rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal leading-6 focus:border-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-100" />
  </label>;
}

export default function PetitionBrief({ type, value, change }) {
  const custody = type === "Police Custody Objections";
  const advocate = !flexible.includes(type) || value.layout !== "structured";
  const legacy = !["Petition","Civil Application","Bail Application"].includes(type) && !advocate;
  const sworn = ["Affidavit","Counter Affidavit"].includes(type);
  const grounds = value.grounds || [{}];
  const set = (key, next) => change({ ...value, [key]: next });
  const field = (key, title, hint, limit, rows) => <Field key={key} title={title} hint={hint} limit={limit}
    rows={rows} value={value[key]} update={text => set(key, text)} />;
  return <section className="space-y-4 rounded-xl border border-indigo-100 bg-white p-4">
    <h4 className="font-semibold text-slate-900">{custody ? "Counter to a police custody application" : "Court and parties"}</h4>
    {flexible.includes(type) && <label className="block text-sm font-semibold">Draft layout
      <select className="ml-3 rounded-lg border bg-white p-2" value={value.layout || "advocate"} onChange={e=>set("layout",e.target.value)}>
        <option value="advocate">Advocate format · numbered submissions</option>
        <option value="structured">Structured format · synopsis and sections</option>
      </select>
    </label>}
    {legacy ? <p className="text-sm text-slate-600">The original template uses case records and the drafting instructions below.</p> : <>
    <p className="text-sm text-slate-600">{advocate ? "This English layout uses your case details and numbered submissions. Enter each party on a separate line. Check the order and roles against the court record." : "Review the proposed annexures against the original documents."}</p>
    <div className="grid gap-3 md:grid-cols-2">
      {advocate && field("court","Court heading","Defaults to the court saved on the case.",300)}
      {advocate && field("reference","Case or crime number","Include the prefix and year as filed.",300)}
      {field("applicant",advocate ? "Represented parties" : "Applicant","Name, capacity, occupation and address as appropriate",2500,3)}
      {field("respondent","Opposite parties","Name, designation and address",2500,3)}
      {advocate && <label className="block text-sm font-medium">Represented parties appear
        <select className="mt-1 block w-full rounded-lg border bg-white p-2" value={value.client_position || "auto"} onChange={e=>set("client_position",e.target.value)}>
          <option value="auto">Use document default</option><option value="first">First</option><option value="second">Second</option>
        </select>
      </label>}
      {advocate && field("filing_for","Filed on behalf of","Party designation for the title and signature",300)}
      {advocate && field("first_role","First party label","Leave blank for default",300,1)}
      {advocate && field("second_role","Second party label","Leave blank for default",300,1)}
      {advocate && field("heading","Document title","Optional exact heading",300)}
      {advocate && !custody && field("subtitle","Subtitle or provision","Only include a provision checked by counsel",300)}
      {custody && field("accused_numbers","Accused numbers","Numbers as recorded in this case",300,1)}
      {custody && field("bail_status","Remand and current custody","State the relevant order, date and present position",800)}
      {sworn && field("deponent","Deponent","Identity, address and capacity",300)}
      {field("challenged_action", "Subject of the application", "Identify the decision or omission, date, reference and effect.", 800, 3)}
      {!custody && field("jurisdiction_basis", "Jurisdiction and maintainability", "State the enabling provision, connection to the forum and any other remedy.", 1200, 3)}
      {type === "Bail Application" && field("bail_status", "Bail and custody details", "Regular or anticipatory, FIR, station, custody or apprehension, prior applications.", 800)}
      {type === "Bail Application" && field("undertakings", "Authorised undertakings", "Only commitments the applicant can make.", 800)}
    </div>
    {field("history", "Procedural history", "One event per line. Include prior proceedings, orders and current status.", 2000, 3)}
    <div className="flex items-center justify-between">
      <h4 className="font-semibold">{custody ? "Point-by-point objections" : "Submissions"}</h4>
      <button type="button" disabled={grounds.length >= 20} onClick={() => set("grounds", [...grounds, {}])}
        className="rounded-lg border border-indigo-200 px-3 py-2 text-sm font-semibold text-indigo-700 disabled:opacity-50">+ Add submission</button>
    </div>
    {grounds.map((ground, i) => <fieldset key={i} className="rounded-lg bg-slate-50 p-3">
      <div className="mb-2 flex justify-between text-sm font-semibold">
        <span>Submission {i+1}</span>
        {grounds.length > 1 && <button type="button" className="text-red-700" onClick={() => set("grounds", grounds.filter((_, n) => n !== i))}>Remove</button>}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {[...(advocate ? [["record","Page, line or paragraph","Identify the document and exact location",300]] : []),["issue","Issue","What specific error do you challenge?",250],
          ["facts","Supporting facts","Which event or entry supports this ground? Include dates or document references.",1200],
          ["argument","Submission","Explain the error and address the strongest contrary fact. Include only checked authorities.",1400],
          ["consequence","Resulting prejudice","How did the error affect the outcome or your client?",700]].map(([key,title,hint,limit]) =>
            <Field key={key} title={title} hint={hint} limit={limit} value={ground[key]}
              update={v=>set("grounds",grounds.map((g,n)=>i===n?{...g,[key]:v}:g))} />)}
      </div>
    </fieldset>)}
    {advocate && field("alternatives",custody ? "Safeguards sought if custody is granted" : "Alternative directions, if any","One requested direction per line. Only include requests authorised for this matter.",3500,4)}
    {advocate && (sworn || type==="Written Statement") && field("verification","Verification","Enter the exact verification with the relevant paragraph numbers and sources.",3500,3)}
    {field("relief","Final orders sought","One order per line, starting with a verb such as direct or set aside. Identify who must do what.",1500,3)}
    <div className="grid gap-3 md:grid-cols-2">
      {field("interim","Interim order, if needed","Specify temporary protection and duration.",750)}
      {field("urgency","Why relief cannot wait","Identify the deadline and the harm before final disposal.",900)}
    </div>
    {advocate && <div className="grid gap-3 sm:grid-cols-3">
      {field("counsel","Counsel name","For the closing block",300,1)}
      {field("date","Date","Filing date",300,1)}
      {field("place","Place","Filing location",300,1)}
    </div>}
    </>}
  </section>;
}

export function DraftReader({ text }) {
  const [full, setFull] = useState(false);
  const courtCopy = text.includes("Between:-") && text.includes("Counsel for ");
  const parts = text.split(/\n{2,}/);
  const signed = parts.findIndex(p=>p.startsWith("Counsel for "));
  return <section className="mt-4 rounded-xl border border-slate-200">
    <div className="flex justify-between border-b border-slate-200 px-4 py-2 text-xs text-slate-600">
      <span>{text.trim().split(/\s+/).length} words</span>
      <button type="button" className="font-semibold text-indigo-700" onClick={()=>setFull(!full)}>{full ? "Collapse draft" : "Read full draft"}</button>
    </div>
    <article className={`mx-auto max-w-3xl space-y-3 break-words px-5 py-6 font-serif text-base leading-7 text-slate-900 ${full ? "" : "max-h-[32rem] overflow-y-auto"}`}>
      {parts.map((block,i)=><p key={i} className={`whitespace-pre-wrap ${courtCopy ? (block.startsWith("…") || i===signed || i===signed-1 ? "text-right" : block.startsWith("PRAYER:-") ? "font-semibold" : (i===0 || (i>1 && block.toUpperCase()===block && block!=="AND")) ? "text-center" : "text-justify") : ""} ${block === block.toUpperCase() && block.length<100 ? "font-semibold tracking-wide" : ""}`}>
        {block.split(/(\[VERIFY [^\]]+\])/g).map((part,k)=>part.startsWith("[VERIFY ") ? <mark className="bg-amber-100" key={k}>{part}</mark> : part)}
      </p>)}
    </article>
  </section>;
}

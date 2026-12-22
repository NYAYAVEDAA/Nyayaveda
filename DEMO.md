# NYAYAVEDA | Mentor demonstration

**Opening line**  
“Imagine you have six research documents, two of which disagree. I’ll show how a lawyer can find both, check exactly what they say, and share just one document with a junior.”

## Before the meeting

Open Practice_Tour.html in Edge or Chrome for a self-contained tour of recorded screens. Use the arrow keys. Click a screenshot to enlarge. Keep this available if the lab network is unreliable.

For the live demo use a new extracted folder. Install Python 3.12 with the Windows launcher and Node.js 22.14+ with npm. Run START_WINDOWS.cmd while online before the meeting. Allow time for dependencies and keep both windows running. The launcher runs dependency installation again each time. To restart offline after successful installation use the two commands below from separate PowerShell windows at the project root.

~~~powershell
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

~~~powershell
Set-Location frontend
npm run dev -- --host 127.0.0.1 --strictPort
~~~

Open http://127.0.0.1:5173/register and register a Senior Lawyer using a fictional profile and unique test password. After registration use Dashboard → My Legal Knowledge. Direct path /knowledge. Admin and public accounts cannot access the library. Use an InPrivate window for a second account with role Junior Lawyer. Install Tesseract with English on PATH before starting the API if you want to demonstrate scans.

## Seven-minute live script

| Time | Do this | Point out |
|---|---|---|
| 0:00 | Select Load fictional demo once on a fresh senior account. | Six examples are created through the regular indexing API. Every name and provision in this exercise is fictional. |
| 0:40 | Search for Willow partition survey. | Look for the practice manual, conference note, mock ruling and previous case. Ranking within each group uses local vectors, BM25 and reciprocal rank fusion. |
| 1:20 | Expand the two flagged passages. | The circular requires a register and the mock ruling says it is not required. A separate sentence reports repeal. Check the originals before relying on either. |
| 2:00 | Add reference → title Willow training record → Book → upload example/Willow_Training.pdf → Save and index. Search Mulberry survey. | The boundary markers come from page 2. Open the reference to inspect both pages. Uploading the same bytes twice should show a duplicate warning. |
| 2:50 | Open the conference note, Edit, add a line, save, reopen and select Version 1. | Earlier revisions remain available to the owner. Reindexing or editing clears shares. Archive hides an entry from retrieval. |
| 3:30 | In Firm & Team create Training Chamber and add the already registered junior by email. Open the manual in the senior library and choose that member. Share current text and confirm the named recipient. Refresh the junior library. | The junior sees the manual alone. Return to the senior view, reopen the manual and revoke access. Refresh the junior page. Previously seen text cannot be recalled. |
| 4:40 | In a new empty account search Latest partition remedies and choose Allow public fallback · Partition. | Only a fixed topic can leave the library. In the offline setup you see the provider warning and no reliable answer. Never present this step as live web verification. |
| 5:15 | Create a civil case titled Willow partition. Open Drafting and the knowledge link. Search partition. | The review panel identifies prior arguments and templates. No automatic insertion into a shared case. |
| 6:00 | Create a separate fictional criminal case. Choose Drafting → Police Custody Objections. Use accused numbers 4 and 5, opposing party State through the local police station and safeguard Record the duration of each session. Prepare draft for review. | Show the counter and prayer. Use example/custody.json for fuller instructions and compare example/Sample_Custody_Objections.pdf. Read the draft and check each allegation before use. |

## Mentor questions

**Why use both retrieval methods?** BM25 rewards precise terms. The existing local vector encoder uses tokens, character sequences and a legal concept map. Reciprocal rank fusion combines their positions in each ranked list. It cannot determine whether a court decision remains good law.

**What stops a junior from seeing another matter?** The server checks authenticated roles, current grants, active firm membership and existing case permissions. The two-account demo tests the behavior after revocation. The access log records identifiers and action types.

**Can a model invent a citation here?** The library returns excerpts and matched citation strings. An optional model may select a public excerpt by index. The legal reliability of the underlying text still needs human review. The original case agents have separate model settings.

**What would you improve next?** Benchmark real redacted materials with advocates, add a current primary-text and amendment feed, test real provider outages and move heavy OCR into a bounded background worker.

**Closing line**  
“The evidence I can show today is a traceable page, a disagreement the lawyer can check, and a permission change enforced on the next request.”

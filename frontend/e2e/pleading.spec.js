import {test,expect} from "@playwright/test";
test("lawyer prepares a petition with separate grounds and relief", async ({page})=>{
  const api = page.request;
  const r = await api.post("/api/v1/auth/register",{data:{name:"Demo Counsel",email:"demo-counsel@example.com",role:"senior",password:"TestOnly#4921"}});
  expect(r.status()).toBe(201);
  const headers={Authorization:"Bearer "+(await r.json()).access_token};
  const c = await api.post("/api/v1/cases",{headers,data:{title:"Permit renewal",category:"Civil",client_name:"Demo applicant",case_number:"D-25",court_name:"Demo Court"}});
  expect(c.status()).toBe(201);
  const id=(await c.json()).case_id;
  await page.goto("/cases/"+id);
  await page.getByRole("button",{name:"Drafting",exact:true}).click();
  await page.locator("select").filter({has:page.locator('option[value="Petition"]')}).selectOption("Petition");
  await page.getByLabel("Draft layout").selectOption("structured");
  await page.getByLabel("Subject of the application").fill("The Board refused renewal.");
  await page.getByLabel("Supporting facts").fill("The receipt bears reference QX-52.");
  await page.getByLabel("Submission",{exact:true}).fill("The refusal does not explain the receipt.");
  await page.getByLabel("Final orders sought").fill("direct the Board to reconsider QX-52");
  await page.getByLabel("Interim order, if needed").fill("preserve the register");
  await page.getByRole("button",{name:"Prepare draft for review"}).click();
  await expect(page.locator("article").filter({hasText:"FINAL PRAYER"}).first()).toContainText("reconsider QX-52",{timeout:20000});
  await page.getByRole("button",{name:"Read full draft"}).first().click();
  await expect(page.getByText("INTERIM PRAYER",{exact:true})).toBeVisible();
});

test("counter to police custody follows the advocate layout", async ({page}) => {
  const api=page.request;
  const r=await api.post("/api/v1/auth/register",{data:{name:"Sample Counsel",email:"counter@example.com",role:"senior",password:"TestOnly#4921"}});
  expect(r.status()).toBe(201);
  const headers={Authorization:"Bearer "+(await r.json()).access_token};
  const c=await api.post("/api/v1/cases",{headers,data:{title:"Sample custody hearing",category:"Criminal",client_name:"Party A",case_number:"Crime No. TEST-27",court_name:"Sample Court"}});
  await page.goto("/cases/"+(await c.json()).case_id);
  await page.getByRole("button",{name:"Drafting",exact:true}).click();
  await page.locator("select").filter({has:page.locator('option[value="Police Custody Objections"]')}).first().selectOption("Police Custody Objections");
  await page.getByLabel("Accused numbers").fill("4 and 5");
  await page.getByLabel("Opposite parties").fill("State through the local police station");
  await page.getByLabel("Safeguards sought").fill("Record the duration of each session.");
  await page.getByRole("button",{name:"Prepare draft for review"}).click();
  const copy=page.locator("article").filter({hasText:"COUNTER/OBJECTIONS"}).first();
  await expect(copy).toContainText("PRAYER:-",{timeout:20000});
  await expect(copy).toContainText("Accused Nos. 4 and 5");
  await expect(copy).toContainText("Record the duration");
  await expect(page.getByText(/Private review ·/)).toBeVisible();
  if(process.env.DEMO_DIR){await copy.scrollIntoViewIfNeeded();await page.screenshot({path:process.env.DEMO_DIR+"/08.png"})}
  await expect(copy).not.toContainText("SYNOPSIS");
});

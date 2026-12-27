"""Disposable browser/API role matrix QA. Never run against a hosted public URL."""
import os
import re
import secrets
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

BASE=os.getenv("SMOKE_BASE","http://localhost:10000").rstrip("/")
if urlsplit(BASE).hostname not in {"localhost","127.0.0.1"}:
    raise SystemExit("Browser QA requires disposable local/CI app")
EXAMPLE={"title":"Fictional role-matrix assessment","product":"Demo tablet","market":"Fictional market",
         "description":"Transfer sterile filling to a new production line. Validation evidence is pending."}
ROLES=("requester","reviewer","approver","auditor")
def api(page,path,body=None,status=200):
    url=BASE+"/api/service/"+path
    if body is None: r=page.request.get(url)
    else: r=page.request.post(url,data=body,headers={"Origin":BASE,"Content-Type":"application/json"})
    assert r.status==status,(path,r.status,status)
    return r.json()

with sync_playwright() as pw:
    args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"]
    browser=pw.chromium.launch(headless=True,args=args,**({"executable_path":os.environ["QA_CHROMIUM_PATH"]} if os.getenv("QA_CHROMIUM_PATH") else {}))
    try:
        def register(label):
            page=browser.new_page(viewport={"width":390,"height":844})
            email="qa-"+secrets.token_hex(8)+"@example.invalid";password="test-"+secrets.token_urlsafe(20)
            page.goto(BASE+"/")
            page.get_by_role("button",name="Sign up",exact=True).click()
            page.get_by_label("Full name").fill("Fictional "+label)
            page.get_by_label("Email").fill(email)
            page.get_by_label("Password").fill(password)
            page.get_by_role("button",name="Create account").click()
            expect(page.get_by_role("combobox",name="Select workspace")).to_be_visible(timeout=30000)
            return page,email,password

        owner,email,password=register("admin")
        owner.get_by_role("button",name="+ Create organization").click()
        owner.get_by_label("Organization name").fill("Fictional QA team")
        owner.get_by_role("button",name="Create",exact=True).click()
        expect(owner.get_by_text("Manage team members & invitations",exact=True)).to_be_visible()
        owner.get_by_text("Manage team members & invitations",exact=True).click()
        expect(owner.get_by_text("Active members",exact=True)).to_be_visible()
        organization=owner.get_by_role("combobox",name="Select workspace").input_value()
        scope="?organization="+organization
        owner_ref=api(owner,"team/identity")["recipient"]
        assert api(owner,"team"+scope)["members"]==[{"recipient":owner_ref,"role":"admin","self":True}]
        # Create a case from the actual UI; verify persisted ID and actor.
        owner.get_by_role("button",name="+ New assessment").click()
        owner.get_by_role("button",name="Use fictional example").click()
        owner.get_by_label("Change title").fill(EXAMPLE["title"])
        owner.get_by_role("button",name=re.compile("Run local AI assessment")).click()
        expect(owner.get_by_role("heading",name=EXAMPLE["title"],exact=True)).to_be_visible()
        case=api(owner,"changes"+scope)[0];cid=case["id"]
        assert case["title"]==EXAMPLE["title"] and api(owner,"changes")==[]
        review={"area":case["area"],"decision":"In review","note":"Fictional role QA","completed":[]}
        # Reload and reauthenticate the owner, verify stable membership.
        owner.get_by_role("button",name=re.compile("Sign out")).click()
        expect(owner.get_by_label("Email")).to_be_visible()
        owner.get_by_label("Email").fill(email);owner.get_by_label("Password").fill(password)
        owner.get_by_role("button",name="Sign in",exact=True).last.click()
        expect(owner.get_by_role("combobox",name="Select workspace")).to_be_visible()
        owner.get_by_role("combobox",name="Select workspace").select_option(organization)
        expect(owner.get_by_role("button",name=EXAMPLE["title"],exact=True)).to_be_visible()
        owner.get_by_text("Manage team members & invitations",exact=True).click()
        members={}
        for role in ROLES:
            p,_,_=register(role)
            p.get_by_text("Join an organization",exact=True).click()
            ref=api(p,"team/identity")["recipient"]
            expect(p.get_by_label("My account reference")).to_have_value(ref)
            owner.get_by_label("Recipient account reference").fill(ref)
            owner.get_by_label("Assign role").select_option(role)
            owner.get_by_role("button",name="Create invitation").click()
            token_field=owner.get_by_role("textbox",name="One-time invitation token")
            expect(token_field).to_be_visible()
            token=token_field.input_value()
            p.get_by_label("Invitation token",exact=True).fill(token)
            p.get_by_role("button",name="Accept invitation").click()
            expect(p.get_by_role("combobox",name="Select workspace")).to_have_value(organization)
            assert api(p,"team/accept",{"token":token},404)["detail"]
            owner.get_by_role("button",name="Hide token").click()
            members[role]=(p,ref,token)
        # UI roles and direct API attempts agree. Approver is read-only in 0.2;
        # approval transitions are scoped to 0.3, not faked here.
        for role,(p,ref,token) in members.items():
            expect(p.get_by_role("button",name=EXAMPLE["title"],exact=True)).to_be_visible()
            expect(p.get_by_role("button",name="+ New assessment")).to_have_count(int(role=="requester"))
            expect(p.get_by_role("button",name=re.compile("Audit trail"))).to_have_count(int(role=="auditor"))
            expect(p.get_by_role("button",name=re.compile("Billing"))).to_have_count(0)
            expect(p.get_by_text("Manage team members & invitations",exact=True)).to_have_count(0)
            p.get_by_role("button",name=EXAMPLE["title"],exact=True).click()
            save=p.get_by_role("button",name="Save review")
            expect(save).to_be_enabled() if role=="reviewer" else expect(save).to_be_disabled()
            assert any(c["id"]==cid for c in api(p,"changes"+scope))
            api(p,"team"+scope,status=403)
            api(p,"team/member"+scope,{"recipient":ref,"role":"admin"},403)
            api(p,"billing"+scope,status=403)
            api(p,"billing/demo-upgrade"+scope,{},403)
            api(p,"audit"+scope,status=200 if role=="auditor" else 403)
            api(p,f"changes/{cid}/review"+scope,review,status=200 if role=="reviewer" else 403)
            api(p,"changes"+scope,{**EXAMPLE,"title":"Requester QA assessment"},status=201 if role=="requester" else 403)
            # On small screens, content should not exceed the viewport.
            assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"),role
            if role=="reviewer":
                p.get_by_label("Reviewer notes").fill("Fictional UI review saved")
                p.get_by_role("button",name="Save review").click()
                expect(p.get_by_role("status")).to_contain_text("Review saved")
                assert any(c["id"]==cid and c["reviewer_note"]=="Fictional UI review saved" for c in api(p,"changes"+scope))
            if role=="requester":
                p.get_by_role("button",name="+ New assessment").click()
                p.get_by_role("button",name="Use fictional example").click()
                p.get_by_label("Change title").fill("Fictional requester UI case")
                p.get_by_role("button",name=re.compile("Run local AI assessment")).click()
                expect(p.get_by_role("heading",name="Fictional requester UI case",exact=True)).to_be_visible()
        # Auditor UI can show audit actions, and owner can use the simulated
        # subscription action. It never performs payment.
        auditor=members["auditor"][0]
        auditor.get_by_role("button",name=re.compile("Audit trail")).click()
        expect(auditor.get_by_text("Workspace activity",exact=True)).to_be_visible()
        owner.get_by_role("button",name=re.compile("Billing")).click()
        owner.get_by_role("button",name="Simulate upgrade").click()
        expect(owner.get_by_role("button",name="Demo upgraded")).to_be_visible()
        assert api(owner,"billing"+scope)["demo_only"] is True
        # Nonmembers and guests cannot reach a guessed organization/case.
        outsider,_,_=register("outsider")
        other_org=api(outsider,"organizations",{"name":"Fictional unrelated organization"},201)
        assert other_org["id"]!=int(organization)
        for path in ("changes","audit","billing","team"):
            api(outsider,path+scope,status=404)
        api(outsider,f"changes/{cid}/review"+scope,review,status=404)
        guest=browser.new_page(viewport={"width":390,"height":844})
        guest.goto(BASE+"/");guest.get_by_role("button",name=re.compile("Continue as guest")).click()
        expect(guest.get_by_role("button",name="+ New assessment")).to_be_visible()
        for path in ("changes","audit","billing","team"):api(guest,path+scope,status=403)
        expect(guest.get_by_role("combobox",name="Select workspace")).to_have_count(0)
        # Revocation / demotion tested from previously authorized sessions.
        reviewer,ref,_=members["reviewer"]
        owner.on("dialog",lambda d:d.accept())
        member_row=owner.locator(".team-row").filter(has=owner.get_by_role("combobox",name="Role for "+ref,exact=True))
        owner.get_by_role("combobox",name="Role for "+ref,exact=True).select_option("auditor")
        expect(owner.get_by_role("combobox",name="Role for "+ref,exact=True)).to_have_value("auditor")
        reviewer.bring_to_front();reviewer.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(reviewer.get_by_role("combobox",name="Select workspace").locator("option:checked")).to_have_text("Fictional QA team (auditor)")
        expect(reviewer.get_by_role("button",name=re.compile("Audit trail"))).to_be_visible()
        api(reviewer,f"changes/{cid}/review"+scope,review,status=403)
        member_row.get_by_role("button",name="Revoke access").click()
        expect(member_row).to_have_count(0)
        api(reviewer,"changes"+scope,status=404)
        api(reviewer,f"changes/{cid}/review"+scope,review,status=404)
        reviewer.bring_to_front();reviewer.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(reviewer.get_by_role("combobox",name="Select workspace")).to_have_value("personal")
        expect(reviewer.get_by_role("button",name=EXAMPLE["title"],exact=True)).to_have_count(0)
        events=api(owner,"audit"+scope)
        revoked=next(e for e in events if e["action"]=="membership.revoked")
        assert revoked["detail"]=={"actor":owner_ref,"recipient":ref,"previous_role":"auditor","role":None}
        for _,_,token in members.values():
            assert token not in str(events) and token not in str(api(owner,"team"+scope))
        # Keep synthetic tokens in process memory only; do not print log values.
        log_text=None
        if os.getenv("QA_ACCESS_LOG_PATH"):
            log_text=Path(os.environ["QA_ACCESS_LOG_PATH"]).read_text()
        elif os.getenv("QA_HOSTED_CONTAINER")=="pharma-ci-web":
            result=subprocess.run(["docker","logs","pharma-ci-web"],capture_output=True,text=True,check=True)
            log_text=result.stdout+result.stderr
        if log_text is not None:
            assert "/v1/team/accept" in log_text,"Expected invitation access log is absent"
            assert all(token not in log_text for _,_,token in members.values()),"Invitation token appeared in access logs"
            print("PASS invitation-token access log redaction")
        print("PASS TC-101/102/103/104/105: five actual role sessions, mobile UI role matrix, tenant denial, re-login, demotion/revocation focus refresh, audit and invitation redaction.")
    finally:
        browser.close()

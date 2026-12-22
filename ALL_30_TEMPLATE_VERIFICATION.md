# All 30 Template Verification — Phase 3C.1

**Independent Result:** **`30/30` registered templates specialized | `0/30` generic fallback | `30/30` PASS**

| # | Template ID | Document Type | HTTP | Words / Court | Mech. Labels | Uniq. Ratio | Implementation Tier | Status |
| ---: | --- | --- | :---: | :---: | :---: | :---: | --- | :---: |
| 1 | `tpl_custody_objections_v1` | Police Custody Objections | 201 | 401 / 401 | 0 | 1.0 | `specialized_both_court_and_profile` | **PASS** |
| 2 | `tpl_legal_notice_in_v2` | Legal Notice | 201 | 582 / 531 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 3 | `tpl_petition_hc_v2` | Petition | 201 | 347 / 347 | 0 | 1.0 | `specialized_court_copy` | **PASS** |
| 4 | `tpl_counter_affidavit_v2` | Counter Affidavit | 201 | 368 / 368 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 5 | `tpl_affidavit_gen_v2` | Affidavit | 201 | 329 / 329 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 6 | `tpl_bail_bnss_v2` | Bail Application | 201 | 355 / 355 | 0 | 1.0 | `specialized_court_copy` | **PASS** |
| 7 | `tpl_civil_app_cpc_v2` | Civil Application | 201 | 347 / 347 | 0 | 1.0 | `specialized_court_copy` | **PASS** |
| 8 | `tpl_written_statement_cpc_v2` | Written Statement | 201 | 361 / 361 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 9 | `tpl_mou_in_v2` | Memorandum of Understanding | 201 | 619 / 568 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 10 | `tpl_agreement_contract_in_v2` | Agreement | 201 | 626 / 575 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 11 | `tpl_case_summary_in_v2` | Case Summary | 201 | 622 / 571 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 12 | `tpl_legal_opinion_in_v2` | Legal Opinion | 201 | 621 / 570 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 13 | `tpl_reply_in_v2` | Reply | 201 | 613 / 562 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 14 | `tpl_custom_in_v2` | Custom Document | 201 | 577 / 526 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 15 | `tpl_regular_bail_bnss_v2` | Regular Bail Petition | 201 | 684 / 633 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 16 | `tpl_anticipatory_bail_bnss_v2` | Anticipatory Bail Petition | 201 | 653 / 602 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 17 | `tpl_criminal_petition_bnss_v2` | Criminal Petition | 201 | 661 / 610 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 18 | `tpl_civil_petition_cpc_v2` | Civil Petition | 201 | 638 / 587 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 19 | `tpl_writ_petition_art226_v2` | Writ Petition | 201 | 681 / 630 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 20 | `tpl_appeal_petition_v2` | Appeal Petition | 201 | 638 / 587 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 21 | `tpl_property_partition_v2` | Property Partition Suit | 201 | 692 / 641 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 22 | `tpl_family_court_v2` | Family Court Petition | 201 | 619 / 568 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 23 | `tpl_maintenance_petition_v2` | Maintenance Petition | 201 | 634 / 583 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 24 | `tpl_divorce_petition_v2` | Divorce Petition | 201 | 651 / 600 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 25 | `tpl_child_custody_v2` | Child Custody Petition | 201 | 578 / 527 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 26 | `tpl_interim_app_v2` | Interim Application | 201 | 644 / 593 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 27 | `tpl_consumer_complaint_cpa2019_v2` | Consumer Complaint | 201 | 610 / 559 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 28 | `tpl_injunction_o39_v2` | Injunction Application | 201 | 723 / 672 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 29 | `tpl_criminal_revision_v2` | Criminal Revision Petition | 201 | 655 / 604 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |
| 30 | `tpl_discharge_petition_v2` | Discharge Petition | 201 | 654 / 603 | 0 | 1.0 | `specialized_phase3c_profile` | **PASS** |

- Generic fallback remains preserved strictly for unexpected/unsupported document names outside the 30 registered templates.
- Zero mechanical internal labels (`- Case Fact:`, `- Supporting Evidence:`, `- Relief Connection:`) leaked into any court-facing body.

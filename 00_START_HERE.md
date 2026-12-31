# Grievance360 AI — Phase 1 Complete Package

**Tagline:** *From Complaint Submission to Intelligent Resolution.*  
**Prototype Notice:** Independent student/hackathon project inspired by the citizen-service experience of Maharashtra's Aaple Sarkar portal. Do not use official government logos or seals or imply government endorsement.

---

## Phase 1 Completion Checklist

- [x] **Step 1.1:** Read project brief & complete 10-page specification PDF
- [x] **Step 1.2:** Define product scope, 3 portals, design system & safety rules (`01_Project_Scope_and_Goals.md`)
- [x] **Step 1.3:** Inspect repository & required CSV datasets (`02_Dataset_Inspection_Report.md`)
- [x] **Step 1.4:** Design system architecture & 8-agent LangGraph workflow (`03_System_Architecture.md`)
- [x] **Step 1.5:** Plan full-stack repository structure (`04_Repository_Structure_Plan.md`)
- [x] **Step 1.6:** Design PostgreSQL schema (21+ tables) & state machine (`05_Database_Schema_Plan.md`)
- [x] **Step 1.7:** Plan versioned `/api/v1` REST APIs, RBAC & idempotency (`06_Backend_API_Plan.md`)
- [x] **Step 1.8:** Create phased roadmap (Phases 1–9) & 3 demo scenarios (`07_Phased_Roadmap_and_Checklist.md`)
- [x] **Step 1.9:** Provide executable dataset inspection utility (`inspect_datasets.py`) + `data/raw/` folder

## Reading Order
1. `01_Project_Scope_and_Goals.md`
2. `02_Dataset_Inspection_Report.md`
3. `03_System_Architecture.md`
4. `04_Repository_Structure_Plan.md`
5. `05_Database_Schema_Plan.md`
6. `06_Backend_API_Plan.md`
7. `07_Phased_Roadmap_and_Checklist.md`

## How to Inspect Official CSVs Once You Have Them
1. Copy the 3 official CSV files into `data/raw/`:
   - `department_directory.csv`
   - `grievance_category_master.csv`
   - `mock_grievance_history.csv`
2. Run:
   ```powershell
   python inspect_datasets.py
   ```

This prints exact headers, row counts, missing-value counts, duplicates, and sample rows without inventing any columns or values.

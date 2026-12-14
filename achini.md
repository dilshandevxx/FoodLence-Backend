# 📘 Achini's 15-Commit Backend Guide (`FoodLence-BackEnd`)

> **Who is this for?** Achini (Frontend Lead) — simple, safe, step-by-step copy-paste tasks to add **15 clean commits** on your backend branch (`achinis`).  
> **Safety Rule:** All changes below are **only** in Dilshan's backend API/service/test files. **Zero** changes are made to Deemantha's (`app/db/alembic/`, `knowledge_base_seed/`) or Rashmika's (`ml/`, `app/nlp/classifier.py`) files.

---

## 🛠️ Before You Start (Do This Once on Your PC)

Before you start editing code, you need to make sure **your PC** has the latest `FoodLence-BackEnd` code and that you are working on **your own branch (`achinis`)** — not `main` or `dilshan`.

### Step 1: Open the Backend Folder in VS Code
1. Open VS Code on your PC and open the **`FoodLence-BackEnd`** folder.
2. Open the Terminal inside VS Code (`Ctrl + ~` or **Terminal → New Terminal**).

### Step 2: Run These Commands One by One

**1. Download the latest updates from GitHub (does not change your files yet):**
```bash
git fetch origin
```
> *Why?* So your PC knows about the latest code on GitHub.

**2. Switch to your `achinis` branch:**
* If you **already have** the `achinis` branch on your PC, run:
  ```bash
  git checkout achinis
  ```
* If VS Code says *"did not match any file(s)"* (meaning you don't have it yet), create it from `origin/dilshan`:
  ```bash
  git checkout -b achinis origin/dilshan
  ```
> *Why?* You should **never** commit directly to `main`. All your 15 commits must go into your `achinis` branch.

**3. Bring Dilshan's backend code into your `achinis` branch:**
*(Skip this step if you just ran `git checkout -b achinis origin/dilshan` above.)*
```bash
git merge origin/dilshan
```
> *Why?* This guide edits files inside Dilshan's backend part. Merging `origin/dilshan` into your `achinis` branch makes sure your PC has the **exact same code** shown in this guide, so you can copy-paste without any errors!

---

### 💡 How Each Commit Works (Repeat 15 Times)
For each commit below:
1. **Open** the file name shown.
2. **Find** the old code and **paste** the new code.
3. **Save** the file (`Ctrl + S`).
4. **Run** the two `git` commands (`git add ...` and `git commit -m "..."`) in your VS Code terminal.

*(Optional)* At any time, you can test that nothing is broken by running:
```bash
pytest tests/test_allergen_engine.py tests/test_analyze.py tests/test_auth.py tests/test_profiles.py -v
```

---

## ✅ Commit 1 — Add `APP_VERSION` to Config

**File to open:** `app/core/config.py`

**1. Find these lines (near line 15):**
```python
    # Application Settings
    PROJECT_NAME: str = "FoodLence Backend"
    API_V1_STR: str = "/api/v1"
```

**2. Add `APP_VERSION` right below `PROJECT_NAME`:**
```python
    # Application Settings
    PROJECT_NAME: str = "FoodLence Backend"
    APP_VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
```

**3. Save the file, then run in terminal:**
```bash
git add app/core/config.py
git commit -m "chore(config): add APP_VERSION setting in config"
```

---

## ✅ Commit 2 — Use `APP_VERSION` in FastAPI App Setup

**File to open:** `app/main.py`

**1. Find these lines (near line 49):**
```python
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AI-Powered Food Ingredient & Allergen Detection Engine",
    version="1.0.0",
```

**2. Replace `"1.0.0"` with `settings.APP_VERSION`:**
```python
app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AI-Powered Food Ingredient & Allergen Detection Engine",
    version=settings.APP_VERSION,
```

**3. Save the file, then run in terminal:**
```bash
git add app/main.py
git commit -m "refactor(main): use settings.APP_VERSION in FastAPI app metadata"
```

---

## ✅ Commit 3 — Add `version` to `/health` Endpoint

**File to open:** `app/main.py`

**1. Find these lines (near line 83):**
```python
@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
```

**2. Add `"version": settings.APP_VERSION,` right below `"status": "healthy",`:**
```python
@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
```

**3. Save the file, then run in terminal:**
```bash
git add app/main.py
git commit -m "feat(health): include application version in /health response"
```

---

## ✅ Commit 4 — Enhance `/api/v1/status` Response

**File to open:** `app/api/v1/router.py`

**1. Find these lines (near line 23):**
```python
@api_router.get("/status", tags=["Status"])
def api_status():
    return {
        "status": "active",
        "api_version": "v1",
```

**2. Add `"service": "FoodLence API",` inside the dictionary:**
```python
@api_router.get("/status", tags=["Status"])
def api_status():
    return {
        "status": "active",
        "service": "FoodLence API",
        "api_version": "v1",
```

**3. Save the file, then run in terminal:**
```bash
git add app/api/v1/router.py
git commit -m "feat(api): add service name to /api/v1/status endpoint"
```

---

## ✅ Commit 5 — Implement Custom App Exceptions

**File to open:** `app/core/exceptions.py`

**1. Replace the `# TODO: Implement` line with this full code:**
```python
from fastapi import HTTPException, status


class ResourceNotFoundError(HTTPException):
    """Raised when a requested database record does not exist."""

    def __init__(self, detail: str = "Requested resource was not found.") -> None:
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


class PermissionDeniedError(HTTPException):
    """Raised when a user tries to access another user's resource."""

    def __init__(self, detail: str = "You do not have permission to access this resource.") -> None:
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
```

**2. Save the file, then run in terminal:**
```bash
git add app/core/exceptions.py
git commit -m "feat(core): implement reusable ResourceNotFoundError and PermissionDeniedError exceptions"
```

---

## ✅ Commit 6 — Add `get_token_subject` Helper in Security

**File to open:** `app/core/security.py`

**1. Scroll to the very bottom of `app/core/security.py` (after `decode_access_token`).**

**2. Paste this helper function at the bottom:**
```python


def get_token_subject(token: str) -> Optional[str]:
    """Extracts the subject (user ID) from a valid JWT token, or returns None."""
    payload = decode_access_token(token)
    if not payload:
        return None
    sub = payload.get("sub")
    return str(sub) if sub else None
```

**3. Save the file, then run in terminal:**
```bash
git add app/core/security.py
git commit -m "feat(security): add get_token_subject helper for JWT payload parsing"
```

---

## ✅ Commit 7 — Add Docstrings to Auth Schemas

**File to open:** `app/schemas/auth.py`

**1. Find `class UserRegister(BaseModel):` (line 7) and `class UserLogin(BaseModel):` (line 13):**
```python
class UserRegister(BaseModel):
    email: EmailStr = Field(..., description="User unique email address")
```

**2. Add a clean docstring inside `UserRegister` and `UserLogin`:**
```python
class UserRegister(BaseModel):
    """Request schema for creating a new FoodLence user account."""

    email: EmailStr = Field(..., description="User unique email address")
    password: str = Field(..., min_length=6, description="Password minimum 6 characters")
    full_name: Optional[str] = Field(None, max_length=100, description="User full display name")


class UserLogin(BaseModel):
    """Request schema for user login with email and password."""

    email: EmailStr = Field(..., description="Registered email address")
    password: str = Field(..., description="Account password")
```

**3. Save the file, then run in terminal:**
```bash
git add app/schemas/auth.py
git commit -m "docs(schemas): add schema docstrings for UserRegister and UserLogin"
```

---

## ✅ Commit 8 — Trim Whitespace on `profile_name` in Profile Schemas

**File to open:** `app/schemas/profile.py`

**1. Find `class ProfileCreate(BaseModel):` (near line 22):**
```python
class ProfileCreate(BaseModel):
    profile_name: str = Field(..., min_length=1, max_length=100, description="Name of profile (e.g. Dilshan, Child)")
    is_primary: bool = Field(False, description="Set as the default scanning profile")
    active_allergens: List[AllergenItem] = Field(default_factory=list, description="List of monitored allergen constraints")
    notes: Optional[str] = Field(None, description="General dietary notes or medical advice")
```

**2. Add the `strip_profile_name` validator inside `ProfileCreate`:**
```python
class ProfileCreate(BaseModel):
    profile_name: str = Field(..., min_length=1, max_length=100, description="Name of profile (e.g. Dilshan, Child)")
    is_primary: bool = Field(False, description="Set as the default scanning profile")
    active_allergens: List[AllergenItem] = Field(default_factory=list, description="List of monitored allergen constraints")
    notes: Optional[str] = Field(None, description="General dietary notes or medical advice")

    @field_validator("profile_name")
    @classmethod
    def strip_profile_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Profile name cannot be blank or whitespace only")
        return cleaned
```

**3. Save the file, then run in terminal:**
```bash
git add app/schemas/profile.py
git commit -m "fix(schemas): strip whitespace and reject blank profile names in ProfileCreate"
```

---

## ✅ Commit 9 — Add Docstrings to Scan History Schemas

**File to open:** `app/schemas/history.py`

**1. Find `class ScanHistoryItem(BaseModel):` (line 7) and `class PaginatedHistoryResponse(BaseModel):` (line 27):**

**2. Add docstrings to each class:**
```python
class ScanHistoryItem(BaseModel):
    """Summary schema for a single food label scan history record."""

    model_config = ConfigDict(from_attributes=True)
```
and
```python
class PaginatedHistoryResponse(BaseModel):
    """Paginated response wrapper for user scan history listings."""

    total: int = Field(..., description="Total count of scan records")
```

**3. Save the file, then run in terminal:**
```bash
git add app/schemas/history.py
git commit -m "docs(schemas): add docstrings to scan history response schemas"
```

---

## ✅ Commit 10 — Add `E202` and `E300` to Known Additives

**File to open:** `app/knowledge_base/allergen_engine.py`

**1. Find `KNOWN_ADDITIVES` (near line 97):**
```python
    "E129": {"name": "Allura Red AC", "category": "Color", "risk": "caution", "explanation": "Red azo dye; monitored for hyperactivity in sensitive individuals."},
    "E211": {"name": "Sodium Benzoate", "category": "Preservative", "risk": "caution", "explanation": "Common food preservative; can form benzene when combined with Vitamin C."},
```

**2. Add `E202` and `E300` right between `E129` and `E211`:**
```python
    "E129": {"name": "Allura Red AC", "category": "Color", "risk": "caution", "explanation": "Red azo dye; monitored for hyperactivity in sensitive individuals."},
    "E202": {"name": "Potassium Sorbate", "category": "Preservative", "risk": "safe", "explanation": "Widely used preservative to prevent mold and yeast growth in foods."},
    "E211": {"name": "Sodium Benzoate", "category": "Preservative", "risk": "caution", "explanation": "Common food preservative; can form benzene when combined with Vitamin C."},
    "E300": {"name": "Ascorbic Acid (Vitamin C)", "category": "Antioxidant", "risk": "safe", "explanation": "Water-soluble antioxidant used to prevent browning and preserve freshness."},
```

**3. Save the file, then run in terminal:**
```bash
git add app/knowledge_base/allergen_engine.py
git commit -m "feat(knowledge_base): add E202 Potassium Sorbate and E300 Ascorbic Acid to KNOWN_ADDITIVES"
```

---

## ✅ Commit 11 — Add Single Allergen Lookup Endpoint

**File to open:** `app/api/v1/endpoints/ingredients.py`

**1. Update line 2 to import `HTTPException`:**
```python
from fastapi import APIRouter, Depends, HTTPException, Query, status
```

**2. Add this endpoint right below `get_supported_allergens`:**
```python


@router.get(
    "/allergens/{allergen_code}",
    status_code=status.HTTP_200_OK,
    summary="Get details for a specific allergen by code",
)
def get_allergen_by_code(allergen_code: str):
    code = allergen_code.lower().strip()
    if code not in CORE_ALLERGEN_TAXONOMY:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Allergen '{allergen_code}' not found.",
        )
    data = CORE_ALLERGEN_TAXONOMY[code]
    return {
        "allergen_code": code,
        "allergen_name": data["name"],
        "default_severity": data["default_severity"],
        "synonyms": data["synonyms"],
    }
```

**3. Save the file, then run in terminal:**
```bash
git add app/api/v1/endpoints/ingredients.py
git commit -m "feat(api): add GET /knowledge/allergens/{allergen_code} endpoint"
```

---

## ✅ Commit 12 — Add Single Additive Lookup Endpoint

**File to open:** `app/api/v1/endpoints/ingredients.py`

**1. Scroll to the bottom of `app/api/v1/endpoints/ingredients.py` (below `get_tracked_additives`).**

**2. Paste this endpoint at the bottom:**
```python


@router.get(
    "/additives/{e_number}",
    status_code=status.HTTP_200_OK,
    summary="Get details for a specific additive by E-number",
)
def get_additive_by_e_number(e_number: str):
    code = e_number.upper().strip()
    if code not in KNOWN_ADDITIVES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Additive '{e_number}' not found.",
        )
    data = KNOWN_ADDITIVES[code]
    return {
        "e_number": code,
        "name": data["name"],
        "category": data["category"],
        "risk_level": data["risk"],
        "explanation": data["explanation"],
    }
```

**3. Save the file, then run in terminal:**
```bash
git add app/api/v1/endpoints/ingredients.py
git commit -m "feat(api): add GET /knowledge/additives/{e_number} endpoint"
```

---

## ✅ Commit 13 — Add Docstrings to `ProfileService`

**File to open:** `app/services/profile_service.py`

**1. Find `class ProfileService:` (near line 11):**
```python
class ProfileService:
    @staticmethod
    def get_profiles_by_user(db: Session, user_id: uuid.UUID) -> List[Profile]:
```

**2. Add a class docstring inside `ProfileService`:**
```python
class ProfileService:
    """Service layer for managing user dietary profiles with a 5-profile account limit."""

    @staticmethod
    def get_profiles_by_user(db: Session, user_id: uuid.UUID) -> List[Profile]:
```

**3. Save the file, then run in terminal:**
```bash
git add app/services/profile_service.py
git commit -m "docs(services): add class docstring to ProfileService"
```

---

## ✅ Commit 14 — Add Docstrings to `HistoryService`

**File to open:** `app/services/history_service.py`

**1. Find `class HistoryService:` (near line 8):**
```python
class HistoryService:
    @staticmethod
    def get_user_history(
```

**2. Add a class docstring inside `HistoryService`:**
```python
class HistoryService:
    """Service layer for querying paginated scan history and detailed audit records."""

    @staticmethod
    def get_user_history(
```

**3. Save the file, then run in terminal:**
```bash
git add app/services/history_service.py
git commit -m "docs(services): add class docstring to HistoryService"
```

---

## ✅ Commit 15 — Add Unit Tests for New Endpoints & Additives

**File to create:** `tests/test_api_status.py` (new file inside `tests/`)

**1. Paste this entire code into `tests/test_api_status.py`:**
```python
import pytest
from fastapi import HTTPException
from app.api.v1.router import api_status
from app.api.v1.endpoints.ingredients import (
    get_supported_allergens,
    get_allergen_by_code,
    get_tracked_additives,
    get_additive_by_e_number,
)


def test_api_status_payload():
    res = api_status()
    assert res["status"] == "active"
    assert res["service"] == "FoodLence API"
    assert res["api_version"] == "v1"


def test_get_allergen_by_code_success_and_not_found():
    all_items = get_supported_allergens()
    assert len(all_items) >= 12

    peanut = get_allergen_by_code("peanut")
    assert peanut["allergen_code"] == "peanut"

    with pytest.raises(HTTPException) as exc:
        get_allergen_by_code("unknown_allergen")
    assert exc.value.status_code == 404


def test_get_additive_by_e_number_success_and_not_found():
    all_additives = get_tracked_additives()
    codes = {a["e_number"] for a in all_additives}
    assert "E202" in codes
    assert "E300" in codes

    e202 = get_additive_by_e_number("e202")
    assert e202["name"] == "Potassium Sorbate"

    with pytest.raises(HTTPException) as exc:
        get_additive_by_e_number("E9999")
    assert exc.value.status_code == 404
```

**2. Run tests to verify everything passes:**
```bash
pytest tests/test_api_status.py tests/test_allergen_engine.py tests/test_analyze.py tests/test_auth.py tests/test_profiles.py -v
```

**3. Commit and push your 15 commits:**
```bash
git add tests/test_api_status.py
git commit -m "test(api): add unit tests for /status, allergen lookup, and additive lookup endpoints"
git push origin achinis
```

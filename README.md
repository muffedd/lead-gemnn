# Lead Gen

Local Google Maps lead-generation workspace powered by SerpApi.

## What it does

- Searches Google Maps leads by industry and location.
- Exports lead data to CSV.
- Opens saved CSVs as editable browser tables.
- Filters mobile numbers, landlines, missing websites, social links, and WhatsApp-ready leads.
- Generates row-specific Tanglish WhatsApp opener messages.
- Lets you edit status, deal value, problem, message, and notes before exporting again.

## Run

```powershell
$env:SERPAPI_KEY="your_serpapi_key"
python lead_gen_ui.py
```

Open:

```text
http://127.0.0.1:8765
```

## Files

- `lead_gen_ui.py` - local browser app and editable lead workspace.
- `lead gen.py` - Google Maps lead extraction script.

Generated lead exports are saved locally in `lead_outputs/` and are intentionally ignored by git.

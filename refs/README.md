# refs/

Reference crops are **not committed**. Regenerate them with:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\fetch_refs.ps1
```

This sparse-clones [lmy414/ai-chan-sheets](https://github.com/lmy414/ai-chan-sheets)
(only `11_Claude娘_Anthropic`) and cuts the 22 individual assets
(3 turnaround views, 8 expressions, 4 outfit pieces, 7 props) into `refs/claude/`.

Character design © ZipZipPipe (胖次狐). Sheets by ai-chan-sheets contributors,
CC BY-NC-SA 4.0.

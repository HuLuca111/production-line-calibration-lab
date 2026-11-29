# Native Power BI validation

**Passed on 2026-11-29 in Microsoft Power BI Desktop 2.160.1151.0.** A fresh copy of the generated PBIP opened, refreshed its embedded M snapshot, and rendered all five visuals. Actual shift-slicer and hourly-bar selections filtered the event table correctly. No report or semantic model was published. [Native results and queries](evidence/native-bi/native-verification.json)

## Installed software and connectors

Initial read-only inspection of uninstall registry entries, current-user Store packages, standard installation paths, and running processes found no Power BI Desktop installation or active Desktop/Analysis Services instance. This was not an exhaustive disk search. No connected document-control session or Power BI connector was available. The subsequent user-authorized official installation completed with MSI status **0**, and the installed runtime was used for the successful checks below.

The host is x64, with .NET 4.8 and Edge WebView2 158.0.4370.45. Startup, embedded snapshot refresh, local DAX queries and report rendering were exercised directly.

## Official package verification

Downloaded Power BI Desktop 2.160.1151.0 from the [Microsoft Download Center](https://www.microsoft.com/en-us/download/details.aspx?id=58494). Its 720,229,728-byte EXE and embedded MSI both passed Windows Authenticode validation with Microsoft Corporation as signer. Exact hashes, signer details, and source URLs are in [package-verification.json](evidence/native-bi/package-verification.json).

WiX 3.14.1 `dark.exe` extracted the embedded MSI without executing the target installer. WiX DTF `InstallPackage`, opened with `DatabaseOpenMode.ReadOnly`, then extracted its cabinet files into the ignored QA directory. The [WiX implementation](https://github.com/wixtoolset/wix3/blob/wix3141rtm/src/DTF/Libraries/WindowsInstaller.Package/InstallPackage.cs) shows that this operation reads package streams and decompresses files. It does not execute MSI installation actions.

The data-only extraction is **not a Microsoft-supported portable installation**. It could open the project, but its first refresh failed because `Microsoft.PowerBI.OleDb` was not registered. A local native TOM Full refresh exposed the exact class-registration error behind Desktop's generic load dialog. This was an environment failure, not evidence of an M or report defect. [Initial failure and resolution](evidence/native-bi/refresh-diagnosis.json)

The official installer subsequently registered the missing provider. Refresh in the installed Desktop succeeded without changes to the project generator or generated source files. No automatic `ACCEPT_EULA` flag or manual COM-registration workaround was used.

Microsoft documents [Store or EXE installation](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop). Store installation does not require administrator rights; EXE installation does. Microsoft documents MSI extraction for deployment, while an [administrative image](https://learn.microsoft.com/en-us/windows/win32/msi/administrative-installation) is a source for subsequent installation. Those documents do not establish a supported portable runtime.

## Embedded snapshot and field mappings

The existing `tests/test_powerbi_evidence.py` passed: **1 passed**. It reconciles all embedded records against the committed browser dashboard and exported SQL metrics.

A separate static audit checked row shapes and declared types, every report field reference, unique relationship parent keys, and referential integrity. It found 72 shifts, 432 hours and 4,335 trace rows, with no orphan relationship keys or missing projected fields. The M expressions use embedded Base64/GZip JSON and contain no external file, web, SQL, ODBC, or OLE DB data sources. See [static-audit.json](evidence/native-bi/static-audit.json).

These static checks were followed by actual Desktop refresh. Native DAX returned **72 Shifts, 432 Hours and 4,335 Trace rows**; all three native partitions were **Ready**, without partition errors. The baseline/1000 fixture returned 45 departures for [480, 540) and ten job 428 events, matching the static fixture. [Queries and native results](evidence/native-bi/native-verification.json)

The report has one page. Its behavior is same-page filtering from the shift slicer to hourly output and then the representative trace table. It does not define a native drillthrough destination page. Microsoft's [drillthrough documentation](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-drillthrough) describes navigation to a separate detail page; that is a different interaction from this report's design.

## Native report interactions

Both cases were exercised through the real Desktop accessibility controls: the slicer checkbox was toggled, then the appropriate chart data point was invoked. The resulting KPI and event-table rows were read from the rendered visual controls and compared with native DAX results.

| Selected shift and hour | Observed native behavior |
|---|---|
| `baseline / 1000`, [480, 540) | The shift averaged 45.83 parts/hour. The selected hour contained 45 departures and displayed ten events for job 428, from sequence 4053 through 4110. |
| `faster_m2 / 1023`, [600, 660) | The shift averaged 49.50 parts/hour, up 7.17 against its paired baseline. The selected hour contained 50 departures and displayed ten events for job 528, from sequence 5055 through 5109. |

The chart retained its selected hour when the shift changed, and selecting another hour changed the representative job. The second case therefore exercised both a layout/seed change and an hour change.

![Native baseline shift 1000, hour 480, job 428](evidence/native-bi/baseline-1000-hour480.png)

![Native faster-M2 shift 1023, hour 600, job 528](evidence/native-bi/faster-m2-1023-hour600.png)

These are actual Desktop captures cropped to the union of the five report visuals. Application title, account controls, ribbon, local file paths and operating-system chrome are excluded. Only synthetic report data is visible. Per-case accessibility observations are saved beside each image.

## Source identity and scope

An earlier exploratory copy was normalized by Desktop when saved. Final acceptance therefore used a new copy of all 13 original generated files, without a preexisting data cache. After refresh and both interaction checks, all 13 files remained byte-identical to `powerbi/`. Their SHA256 hashes are in [source-manifest.json](evidence/native-bi/source-manifest.json); the semantic-model hash is also recorded in the native results. No generator or generated-source change was necessary.

The evidence covers local Desktop refresh, rendering and the two documented shift/hour selections. The one-page report filters visuals on the same page. The M snapshot reads embedded data. Power BI Service deployment is outside this check.

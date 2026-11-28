@echo off
setlocal
rem Export the Path of Exile 2 data 5thEdict needs, using poe_data_tools
rem (https://github.com/adamthedash/poe_data_tools, CLI v2.2.1).
rem Edit the three paths below, then double-click this file.
rem Output folder layout matches what `python -m edict.load --game` expects.

set "TOOL=D:\Gaming\poe\tools\poe_data_tools.exe"
set "GGPK=D:\Gaming\Grinding Gear Games\Content.ggpk"
set "OUT=D:\Gaming\poe\gamedata"

set "LOG=%OUT%\export_log.txt"
if not exist "%OUT%" mkdir "%OUT%"
set SRC=--patch 2 --ggpk "%GGPK%"
echo === Export started %date% %time% > "%LOG%"

echo [1/4] Data tables (English)...
"%TOOL%" -v %SRC% dump-tables --mode json "%OUT%\tables" ^
  "data/balance/mods.datc64" "data/balance/stats.datc64" "data/balance/tags.datc64" ^
  "data/balance/baseitemtypes.datc64" "data/balance/itemclasses.datc64" ^
  "data/balance/passiveskills.datc64" "data/balance/ascendancy.datc64" >> "%LOG%" 2>&1

echo [2/4] Stat text templates...
"%TOOL%" -v %SRC% extract "%OUT%\statdescriptions" "data/statdescriptions/*.csd" >> "%LOG%" 2>&1

echo [3/4] Item templates (base item tags)...
"%TOOL%" -v %SRC% extract "%OUT%\items" "metadata/items/**/*.it" >> "%LOG%" 2>&1

echo [4/4] Passive tree...
"%TOOL%" -v %SRC% dump-trees "%OUT%\trees" "metadata/passiveskillgraph.psg" >> "%LOG%" 2>&1

echo === Done %date% %time% >> "%LOG%"
echo.
echo Done. Details are in %LOG%
pause

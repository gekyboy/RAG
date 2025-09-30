@echo off
REM Script per eseguire il test di ingestione con debug avanzato su un sottoinsieme di file

echo === Test di Ingestione con Debug Avanzato (Subset) ===
echo.

REM Imposta il percorso Python
set PYTHON_PATH=python

REM Verifica che Python sia disponibile
%PYTHON_PATH% --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Errore: Python non trovato nel PATH.
    exit /b 1
)

REM Verifica che le librerie necessarie siano installate
%PYTHON_PATH% -c "import colorama, tqdm" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Installazione delle librerie necessarie...
    %PYTHON_PATH% -m pip install colorama tqdm
    if %ERRORLEVEL% neq 0 (
        echo Errore nell'installazione delle librerie. Eseguire manualmente: pip install colorama tqdm
        exit /b 1
    )
)

REM Crea le directory necessarie
mkdir "D:\OVV_RAG\rag\output" 2>nul
mkdir "D:\OVV_RAG\rag\output\ingest_reports" 2>nul

REM Crea uno script Python temporaneo per eseguire l'ingestione su un sottoinsieme di file
echo import os, sys, random > "%TEMP%\run_subset_ingest.py"
echo sys.path.insert(0, r"D:\OVV_RAG\rag") >> "%TEMP%\run_subset_ingest.py"
echo from examples.full_ingest_test import main as original_main, find_all_pdfs, global_config, print_debug_header, print_debug_info >> "%TEMP%\run_subset_ingest.py"
echo. >> "%TEMP%\run_subset_ingest.py"
echo def main(): >> "%TEMP%\run_subset_ingest.py"
echo     # Trova tutti i file PDF >> "%TEMP%\run_subset_ingest.py"
echo     pdf_dir = global_config.pdf_dir >> "%TEMP%\run_subset_ingest.py"
echo     all_pdfs = find_all_pdfs(pdf_dir) >> "%TEMP%\run_subset_ingest.py"
echo. >> "%TEMP%\run_subset_ingest.py"
echo     # Seleziona 5 file casuali, uno per ogni capitolo se possibile >> "%TEMP%\run_subset_ingest.py"
echo     chapters = {} >> "%TEMP%\run_subset_ingest.py"
echo     for pdf in all_pdfs: >> "%TEMP%\run_subset_ingest.py"
echo         path_parts = pdf.split(os.path.sep) >> "%TEMP%\run_subset_ingest.py"
echo         chapter = None >> "%TEMP%\run_subset_ingest.py"
echo         for part in path_parts: >> "%TEMP%\run_subset_ingest.py"
echo             if part.startswith("Cap"): >> "%TEMP%\run_subset_ingest.py"
echo                 chapter = part >> "%TEMP%\run_subset_ingest.py"
echo                 break >> "%TEMP%\run_subset_ingest.py"
echo         if chapter: >> "%TEMP%\run_subset_ingest.py"
echo             if chapter not in chapters: >> "%TEMP%\run_subset_ingest.py"
echo                 chapters[chapter] = [] >> "%TEMP%\run_subset_ingest.py"
echo             chapters[chapter].append(pdf) >> "%TEMP%\run_subset_ingest.py"
echo. >> "%TEMP%\run_subset_ingest.py"
echo     # Seleziona un file per capitolo, fino a 5 file >> "%TEMP%\run_subset_ingest.py"
echo     selected_pdfs = [] >> "%TEMP%\run_subset_ingest.py"
echo     for chapter, pdfs in chapters.items(): >> "%TEMP%\run_subset_ingest.py"
echo         if pdfs: >> "%TEMP%\run_subset_ingest.py"
echo             selected_pdfs.append(random.choice(pdfs)) >> "%TEMP%\run_subset_ingest.py"
echo     >> "%TEMP%\run_subset_ingest.py"
echo     # Limita a 5 file >> "%TEMP%\run_subset_ingest.py"
echo     selected_pdfs = selected_pdfs[:5] >> "%TEMP%\run_subset_ingest.py"
echo     >> "%TEMP%\run_subset_ingest.py"
echo     print_debug_header("TEST DI INGESTIONE SU SUBSET") >> "%TEMP%\run_subset_ingest.py"
echo     print_debug_info("Numero file selezionati", len(selected_pdfs)) >> "%TEMP%\run_subset_ingest.py"
echo     for i, pdf in enumerate(selected_pdfs): >> "%TEMP%\run_subset_ingest.py"
echo         print_debug_info(f"File {i+1}", os.path.basename(pdf)) >> "%TEMP%\run_subset_ingest.py"
echo     >> "%TEMP%\run_subset_ingest.py"
echo     # Modifica temporaneamente la funzione find_all_pdfs per restituire solo i file selezionati >> "%TEMP%\run_subset_ingest.py"
echo     import examples.full_ingest_test >> "%TEMP%\run_subset_ingest.py"
echo     examples.full_ingest_test.find_all_pdfs = lambda directory: selected_pdfs >> "%TEMP%\run_subset_ingest.py"
echo     >> "%TEMP%\run_subset_ingest.py"
echo     # Esegui il main originale >> "%TEMP%\run_subset_ingest.py"
echo     return original_main() >> "%TEMP%\run_subset_ingest.py"
echo. >> "%TEMP%\run_subset_ingest.py"
echo if __name__ == "__main__": >> "%TEMP%\run_subset_ingest.py"
echo     sys.exit(main()) >> "%TEMP%\run_subset_ingest.py"

REM Esegui lo script temporaneo
echo Esecuzione del test di ingestione con debug avanzato su un sottoinsieme di file...
%PYTHON_PATH% "%TEMP%\run_subset_ingest.py"

if %ERRORLEVEL% neq 0 (
    echo.
    echo Test fallito! Controlla gli errori sopra.
    del "%TEMP%\run_subset_ingest.py"
    exit /b 1
) else (
    echo.
    echo Test completato con successo!
)

REM Elimina lo script temporaneo
del "%TEMP%\run_subset_ingest.py"

echo.
echo I risultati dettagliati sono disponibili nella directory "output\ingest_reports".
echo.
echo Premi un tasto per continuare...
pause >nul

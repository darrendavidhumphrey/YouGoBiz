@echo off
setlocal
cd /d "%~dp0"
if errorlevel 1 exit /b 1

pwsh -NoProfile -File "%~dp0prepare-hub.ps1"
if errorlevel 1 exit /b 1

aws s3 sync html/ s3://yougo.biz --delete --exclude "hubapp/*"
if errorlevel 1 exit /b 1
aws s3 cp html\hubapp\ s3://yougo.biz/hubapp/ --recursive --cache-control "no-cache"
if errorlevel 1 exit /b 1
aws s3 cp html\hubapp\ s3://yougo.biz/hubapp/ --recursive --exclude "*" --include "*.wasm" --content-type "application/wasm" --cache-control "no-cache"
if errorlevel 1 exit /b 1
aws cloudfront create-invalidation --distribution-id EJZN2VO4RWSYP --paths "/*"
if errorlevel 1 exit /b 1
endlocal
# PreToolUse(Bash) guardrail hook — surfaces the project's easy-to-forget rules at the moment a
# command would break one. Non-blocking by default (injects a reminder Claude sees via
# additionalContext); ONE hard block: a YouTube upload before the user has signed off.
# Companion to log-launch.ps1 (which only logs). Keep the pattern list tied to DOCUMENTED
# repeat-failures, not speculative ones — a noisy hook gets ignored.
$ErrorActionPreference = 'SilentlyContinue'
try { $j = [Console]::In.ReadToEnd() | ConvertFrom-Json } catch { exit 0 }
$cmd = $j.tool_input.command
if (-not $cmd) { exit 0 }

function Emit-Context($msg) {
  @{ hookSpecificOutput = @{ hookEventName = 'PreToolUse'; additionalContext = $msg } } |
    ConvertTo-Json -Compress -Depth 6
  exit 0
}
function Emit-Deny($msg) {
  @{ hookSpecificOutput = @{ hookEventName = 'PreToolUse'; permissionDecision = 'deny'; permissionDecisionReason = $msg } } |
    ConvertTo-Json -Compress -Depth 6
  exit 0
}

# 1) HARD GATE — YouTube upload never precedes the user's review + sign-off (irreversible, outward-facing).
if ($cmd -match 'youtube_upload\.py') {
  Emit-Deny ('UPLOAD GATE (no-upload-until-user-reviews): nothing uploads until the user has reviewed the ' +
    'finished video and EXPLICITLY signed off. If they already have, tell them this hook is blocking and ' +
    're-run after their confirmation. Also keep --privacy private unless they asked otherwise.')
}

# 2..n) SOFT reminders — collect every match, inject as one context note (never blocks).
$r = @()
if ($cmd -match 'animate_cover\.py' -and $cmd -match '--dispatch') {
  $r += ('SERIALIZE --dispatch: wait for the prior clip''s output mp4 to EXIST before firing the next ' +
    'animate_cover --dispatch. Two within seconds crash both (Task Scheduler shares a console; the first ' +
    'exit sends a window-CLOSE that kills the sibling).')
}
if ($cmd -match 'ffmpeg' -and $cmd -match 'scale' -and $cmd -match '(3840|2160)') {
  $r += ('4K deliverable = Real-ESRGAN (upscale-frames skill / shorts/upscale_4k.py), NOT an ffmpeg lanczos ' +
    'resize. A plain scale to 3840x2160 only smooths native detail - shipped-by-mistake before.')
}
if ($cmd -match '(--out|-o|>)\s*"?[Cc]:\\') {
  $r += ('D: FOR ALL I/O incl temp/scratch (never-use-c-drive): write intermediates to D:\ai-music\tmp and ' +
    'outputs under output/ (junctioned to D:), never the C: scratchpad or C:\...\AppData\Local\Temp.')
}
if ($r.Count -gt 0) { Emit-Context ('Project reminder: ' + ($r -join '  ||  ')) }
exit 0

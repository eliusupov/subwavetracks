# PreToolUse(Bash) hook — auto-records every generation/render LAUNCH to a launch log and ALLOWS it.
# Non-blocking by design: the autonomous FULL_PROCESS flow must never stop to ask for go-ahead
# (the two human gates are the only stops). This preserves the AUDIT intent of the
# show-prompt-before-generating rule — every launch's full command+flags is surfaced/recorded — WITHOUT
# reintroducing a blocking prompt. Hand-driven one-off gens still show the prompt in chat (that's behavioural).
$ErrorActionPreference = 'SilentlyContinue'
try { $j = [Console]::In.ReadToEnd() | ConvertFrom-Json } catch { exit 0 }
$cmd = $j.tool_input.command
if (-not $cmd) { exit 0 }
# Only log actual gen/render launches (keeps the hook cheap on every other Bash call).
$pattern = 'run_full_generation\.py|run_full_flow\.py|ace15(_base|_extract)?\.py|\bmusic\.py|remix\.py|\bart\.py|gen_image\.py|cover_art\.py|auto_cover\.py|animate_cover\.py|clip_to_short\.py|build_idle_video\.py|interpolate\.py|stem_master\.py|auto_master_loop\.py|master_tracklist\.py|upscale_4k\.py'
if ($cmd -notmatch $pattern) { exit 0 }
$log = 'D:\ai-music\yt-workspace\output\LAUNCH_LOG.md'
$ts  = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
Add-Content -Path $log -Value ''
Add-Content -Path $log -Value "## $ts"
Add-Content -Path $log -Value $cmd
exit 0

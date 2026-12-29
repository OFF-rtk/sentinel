# Runs guard.py, but only when a rule could cover the command. Loaded by hooks/hooks.json before every shell command:
# most commands then never start Python.
# It is wider than the rules on purpose; guard.py decides. The first line covers gh, and every address on GitHub.
input=$(cat)
case $input in
  *[Gg][Hh]* | *[Gg][Ii][Tt][Hh][Uu][Bb]*) ;;
  *[Gg][Ii][Tt]*push* | *[Gg][Ii][Tt]*pull* | *[Gg][Ii][Tt]*--am* | *[Gg][Ii][Tt]*rebase* | *[Gg][Ii][Tt]*reset*) ;;
  *[Gg][Ii][Tt]*commit* | *[Gg][Ii][Tt]*merge* | *[Gg][Ii][Tt]*revert* | *[Gg][Ii][Tt]*cherry-pick*) ;;
  *[Gg][Ii][Tt]*[!a-z]am[!a-z]* | *[Gg][Ii][Tt]*tag*) ;;
  *[Gg][Ii][Tt]*config*[Uu][Ss][Ee][Rr]*) ;;
  *[Gg][Ii][Tt]*filter-* | *[Gg][Ii][Tt]*[\$@]*) ;; # and a subcommand hidden in a variable
  *sentinel-agent*) ;; # the folder of the App's key
  *) exit 0 ;;
esac

printf '%s' "$input" | python3 -I "$CLAUDE_PLUGIN_ROOT/scripts/guard.py"
status=$?
case $status in
  0 | 2) exit $status ;;
esac
echo "Blocked by the sentinel-sdlc guard: it could not start (is python3 installed?), and this command may need checking." >&2
exit 2

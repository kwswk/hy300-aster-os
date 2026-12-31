import subprocess,pathlib,tempfile
s=pathlib.Path('outputs/Aster/Install Aster OS.command').read_text()
with tempfile.TemporaryDirectory() as t:
 for model in ['HY300','Other']:
  setup="""set -eu
device(){
case "$*" in
"shell getprop ro.product.model") echo MODEL;;
"shell pm path local.aster.tv") echo package:unit;;
"shell dumpsys window") echo 'mCurrentFocus local.aster.tv/local.aster.tv.Home';;
"shell dumpsys package local.aster.tv") echo 'versionName=6.12';;
"shell getprop | grep persist.display.keystone_") for i in 1 2 3 4 5 6 7 8; do echo "keystone_$i"; done;;
"install -r Aster.apk") echo 'simulated install';;
"shell am start "*) echo 'simulated launch';;
"reverse --list") echo 'tcp:8790 tcp:8790';;
*) exit 22;;
esac
}
""".replace('MODEL',model)
  run=setup+s[s.index('stop_install(){'):]
  run=run.replace('/opt/homebrew/bin/adb connect "$target"','true').replace('../../work/',t+'/')
  run='\n'.join('true' if line.startswith(('./Stop','./Start','sleep ')) else 'echo "ASTER OS" | grep -q "ASTER OS"' if line.startswith('curl ') else line for line in run.splitlines())
  assert 'adb' not in run and 'curl' not in run and 'Remote.command' not in run
  r=subprocess.run(['/bin/bash','-c',run],text=True,capture_output=True)
  assert (r.returncode==0)==(model=='HY300'),r
  assert ('simulated install' in r.stdout)==(model=='HY300')
  print('Installer dry run',model,r.returncode)

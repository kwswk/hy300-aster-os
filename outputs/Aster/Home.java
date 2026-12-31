package local.aster.tv;
import android.app.*;
import android.os.*;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.content.*;
import android.content.pm.*;
import android.view.*;
import android.widget.Toast;
import java.util.*;

public class Home extends Activity {
    volatile boolean front;
    static volatile Direct direct;
    android.media.audiofx.Equalizer eq;
    android.media.audiofx.DynamicsProcessing night;
    String sound="Original";
    void toast(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}
    void stopFX(){
        if(eq!=null){eq.release();eq=null;}
        if(night!=null){night.release();night=null;}
        sound="Original";
    }
    void tone(int id){
        stopFX();
        String[] profiles={"Original","Dialogue","Cinema","Music","Night"};
        try{
            if(id==4){
                night=new android.media.audiofx.DynamicsProcessing(0,0,null);
                night.setLimiterAllChannelsTo(new android.media.audiofx.DynamicsProcessing.Limiter(true,true,0,5f,150f,4f,-15f,0f));
                if(night.setEnabled(true)!=0||!night.getEnabled())throw new IllegalStateException();
            }else if(id!=0){
                eq=new android.media.audiofx.Equalizer(0,0);
                for(short i=0;i<eq.getNumberOfBands();i++){
                    int hz=eq.getCenterFreq(i)/1000;
                    int gain=id==1?(hz<400?-450:hz<1000?-150:hz<5500?0:-180):
                             id==2?(hz<100?-180:hz<450?0:hz<1500?-220:hz<5000?-60:-120):
                             (hz<120?0:hz<1500?-160:hz<5000?-90:0);
                    eq.setBandLevel(i,(short)gain);
                }
                if(eq.setEnabled(true)!=0||!eq.getEnabled())throw new IllegalStateException();
            }
            sound=profiles[id];getPreferences(0).edit().putInt("sound",id).apply();
            android.util.Log.i("AsterAudio","Active "+sound);
        }catch(Exception e){
            stopFX();getPreferences(0).edit().putInt("sound",0).apply();
            android.util.Log.w("AsterAudio","Effect unavailable "+e);
            toast("Effect unavailable on this firmware");
        }
    }
    void enableRemote(){
        if(direct==null){direct=new Direct(this);direct.start();}else direct.h=this;
        getPreferences(0).edit().putBoolean("remote",true).apply();
    }
    protected void onPause(){if(movie!=null){filmPosition=movie.getCurrentPosition();filmResume=movie.isPlaying();movie.pause();}front=false;deck.removeCallbacks(deck.tick);super.onPause();}
    public void onTrimMemory(int level){
        super.onTrimMemory(level);
        if(deck!=null&&level>=TRIM_MEMORY_UI_HIDDEN){
            deck.letters.evictAll();
            if(!front&&deck.mode!=1){deck.icons.clear();deck.apps.clear();deck.labels.clear();}
        }
    }
    protected void onDestroy(){closeMovie();
        if(direct!=null&&direct.h==this){direct.shutdown();direct=null;}
        deck.removeCallbacks(deck.tick);stopFX();super.onDestroy();
    }
    int initial(Intent i){
        int p=i.getIntExtra("panel",0);
        return i.getBooleanExtra("grid",false)?2:p==3||p==4||p==7||p==8||p==9?p:0;
    }
    Shell shell; Deck deck;
    @Override public void dump(String prefix,java.io.FileDescriptor fd,java.io.PrintWriter out,String[] args){
        super.dump(prefix,fd,out,args);
        if(deck!=null)out.println(prefix+"AsterHomeCorners="+deck.homeCorners());
    }
    public void onCreate(Bundle b){
        super.onCreate(b);
        deck=new Deck();shell=new Shell(this);
        setContentView(deck);deck.loadFav();handle(getIntent());
        if(getPreferences(0).getBoolean("remote",!deck.lab))enableRemote();
        tone(getPreferences(0).getInt("sound",0));
        getWindow().addOnFrameMetricsAvailableListener(new Window.OnFrameMetricsAvailableListener(){
            public void onFrameMetricsAvailable(Window w,FrameMetrics m,int skipped){
                deck.frames++;if(m.getMetric(FrameMetrics.TOTAL_DURATION)>17000000)deck.slow++;
            }
        },new Handler(getMainLooper()));
    }
    public void onWindowFocusChanged(boolean focus){
        super.onWindowFocusChanged(focus);
        if(focus) getWindow().getDecorView().setSystemUiVisibility(5894);
    }
    protected void onResume(){super.onResume();front=true;if(movie!=null&&filmResume)movie.start();shell.refresh();deck.loadFav();if(getPreferences(0).getBoolean("remote",!deck.lab))enableRemote();deck.invalidate();if(deck.mode==1)deck.refresh();}
    protected void onNewIntent(Intent i){super.onNewIntent(i);closeMovie();if(direct!=null)direct.h=this;deck.mode=initial(i);deck.pos=deck.mode==0?8:0;deck.editing=-1;shell.refresh();deck.invalidate();handle(i);}
    int level=-1,maxVolume;
    public boolean onKeyDown(int key,KeyEvent event){
        if((key==24||key==25||key==164)&&deck!=null){
            android.media.AudioManager audio=(android.media.AudioManager)getSystemService(AUDIO_SERVICE);
            audio.adjustStreamVolume(3,key==164?-100:key==24?1:-1,0);
            level=audio.isStreamMute(3)?0:audio.getStreamVolume(3);
            maxVolume=Math.max(1,audio.getStreamMaxVolume(3));
            deck.removeCallbacks(deck.fade);deck.postDelayed(deck.fade,1800);deck.invalidate();
            return true;
        }
        return super.onKeyDown(key,event);
    }
    AlertDialog typing;
    void handle(Intent i){
        if(i.hasExtra("hardwareSeat")){
            deck.hardwareSeat=i.getBooleanExtra("hardwareSeat",false);
            getPreferences(0).edit().putBoolean("hardwareSeat",deck.hardwareSeat).apply();
            i.removeExtra("hardwareSeat");
            deck.invalidate();
        }
        String frame=i.getStringExtra("previewFrame");
        if(frame!=null){
            i.removeExtra("previewFrame");
            deck.previewFrame(frame,i.getStringExtra("seatModel"));
        }
        String tuning=i.getStringExtra("tune");
        if(tuning!=null&&(tuning.equals("off")||tuning.matches("[0-9]{144}"))){
            deck.profile(tuning.equals("off")?"":tuning);i.removeExtra("tune");
        }
        String action=i.getStringExtra("shortcut");if(action==null)return;
        i.removeExtra("shortcut");
        if(action.matches("(fav|edit)[0-4]")){
            int n=action.charAt(action.length()-1)-48;
            if(action.startsWith("edit"))deck.edit(n);else deck.favorite(n);
        }else if(action.equals("test")){
            android.widget.EditText box=new android.widget.EditText(this);
            box.setSingleLine();box.setHint("Try typing from the paired phone");
            box.setSaveEnabled(false);box.setInputType(0x80001);
            if(typing!=null)typing.dismiss();
            typing=new AlertDialog.Builder(this).setTitle("Keyboard test").setView(box).setPositiveButton("Close",null).show();
            box.requestFocus();
        }
    }
    private android.widget.VideoView movie;
    private android.widget.FrameLayout theater;
    private int filmSize;
    private int filmPosition;
    private boolean filmResume;
    boolean movieOpen(){return movie!=null;}
    void pickMovie(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("video/*");
        try{startActivityForResult(i,701);}
        catch(ActivityNotFoundException absent){
            try{startActivityForResult(i.setAction(Intent.ACTION_GET_CONTENT),701);}
            catch(ActivityNotFoundException missing){toast("No video picker installed");}
        }
    }
    protected void onActivityResult(int code,int result,Intent data){
        super.onActivityResult(code,result,data);
        if(code!=701||result!=RESULT_OK||data==null||data.getData()==null)return;
        if(!"content".equals(data.getData().getScheme())){toast("Choose a video from the Android file picker");return;}
        closeMovie();filmSize=deck.trial;filmPosition=0;filmResume=true;
        theater=new android.widget.FrameLayout(this);theater.setBackgroundColor(Color.BLACK);
        android.widget.VideoView v=new android.widget.VideoView(this);movie=v;
        theater.addView(v,new android.widget.FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        addContentView(theater,new ViewGroup.LayoutParams(-1,-1));
        theater.addOnLayoutChangeListener((view,l,t,r,b,ol,ot,or,ob)->{if(movie==v&&(r-l!=or-ol||b-t!=ob-ot))resizeMovie(filmSize);});
        v.setOnCompletionListener(mp->{if(movie==v)closeMovie();});
        v.setOnErrorListener((mp,what,extra)->{if(movie==v){closeMovie();toast("Could not play this video");}return true;});
        v.setOnPreparedListener(mp->{if(movie==v){if(filmPosition>0)v.seekTo(filmPosition);if(filmResume&&front)v.start();}});
        v.setVideoURI(data.getData());
        toast("↑ ↓   Size      OK   Pause / play      ← →   Seek      Back   Close");
    }
    void resizeMovie(int n){
        if(movie==null)return;
        filmSize=Math.max(85,Math.min(100,n));
        if(theater.getWidth()>0)movie.setLayoutParams(new android.widget.FrameLayout.LayoutParams(
            theater.getWidth()*filmSize/100,theater.getHeight()*filmSize/100,Gravity.CENTER));
    }
    void closeMovie(){
        if(movie==null)return;
        android.widget.VideoView old=movie;movie=null;old.stopPlayback();
        if(theater.getParent() instanceof ViewGroup)((ViewGroup)theater.getParent()).removeView(theater);
        theater=null;deck.requestFocus();
    }
    @Override public boolean dispatchKeyEvent(KeyEvent e){
        int k=e.getKeyCode();
        if(movie==null||k==24||k==25||k==164)return super.dispatchKeyEvent(e);
        if(e.getAction()!=KeyEvent.ACTION_DOWN)return true;
        switch(k){
          case 4:closeMovie();break;
          case 19:case 20:resizeMovie(filmSize+(k==19?1:-1));break;
          case 21:case 22:
            if(movie.getDuration()>0)movie.seekTo(Math.max(0,Math.min(movie.getDuration(),movie.getCurrentPosition()+(k==21?-10000:10000))));break;
          case 23:case 66:case 85:
            if(e.getRepeatCount()==0){filmResume=!movie.isPlaying();if(filmResume)movie.start();else movie.pause();}break;
          default:return super.dispatchKeyEvent(e);
        }
        return true;
    }
    public void onBackPressed(){if(deck.mode>=8)shell.back();else deck.back();}
    class Deck extends View {
        Paint p=new Paint(3);
        int mode=initial(getIntent()),pos=mode==0?8:0,last=8;
        String[] names={"HDMI","AirPlay","Files","All apps","Alignment","Control center","Audio","Phone"};
        String[] sym={"▰","◫","▤","⠿","⊞","⚙","♫","▷"};
        String[] titles={"HDMI input","Cast your screen","Media library","All apps","Align the picture","Control center","Audio","Phone"};
        String[] sub={"Switch to a connected player or console","Open CastBay for AirPlay and DLNA","Browse USB drives and local files","Open your installed apps","Check all four corners and adjust keystone","Wi-Fi, Bluetooth and projector options","Choose a listening profile","Pair a phone over local Wi-Fi"};
        String[] targets={"com.softwinner.awlivetv/.MainActivity","com.weenas.castbay/.MainActivity","com.softwinner.TvdFileManager/.MainUI","","","com.htc.htcsettings/com.htc.activity.HomeActivity","com.htc.htclauncherhighenglishd08/com.htc.activity.HomeActivity","com.android.vending/com.google.android.finsky.tvmainactivity.TvMainActivity"};
        String proj="com.htc.htcsettings/com.htc.activity.ProjectionActivity";
        ArrayList<String> apps=new ArrayList<>(),labels=new ArrayList<>();
        ArrayList<Drawable> icons=new ArrayList<>();
        int white=0xfffafafa,mint=0xff8df4dc;
        final boolean lab;
        Deck(){this("aster_x86_64".equals(Build.PRODUCT));}
        Deck(boolean emulator){
            super(Home.this);
            lab=emulator;
            if(lab){
                Arrays.fill(defaults,"");
                sym[0]="▶";names[0]="Movies";titles[0]="Local movies";sub[0]="Choose a video from Android storage";
                names[1]="Display";titles[1]="Display settings";sub[1]="Adjust the Android display";
                names[2]="Storage";titles[2]="Device storage";sub[2]="Review storage and free space";
                sub[4]="Preview SmartFit and inspect test patterns";
                tools[6]="Display";tools[9]="Default Home";tools[10]="Manage apps";tools[11]="Settings";
            }
            setFocusableInTouchMode(true);requestFocus();
        }
        final String yt="com.google.android.youtube.tv";
        final String[] defaults={yt,"com.android.vending","com.weenas.castbay","com.softwinner.TvdFileManager",""};
        String[] fav=new String[5],caption=new String[5];
        Drawable[] badges=new Drawable[5];
        volatile String favoriteJson="[]";
        volatile String favoriteVersion="0";
        // Build one icon snapshot for the paired remote. Never accept package names over HTTP.
        void publishFavorites(){
            org.json.JSONArray rows=new org.json.JSONArray();
            for(int i=0;i<5;i++){
                org.json.JSONArray row=new org.json.JSONArray();row.put(caption[i]);
                String png="";
                if(badges[i]!=null||yt.equals(fav[i]))try{
                    Bitmap bm=Bitmap.createBitmap(96,96,Bitmap.Config.ARGB_8888);
                    Canvas cv=new Canvas(bm);
                    if(badges[i]!=null){
                        Drawable badge=badges[i];Rect old=badge.copyBounds();
                        badge.setBounds(0,0,96,96);badge.draw(cv);badge.setBounds(old);
                    }else{
                        Paint red=new Paint(Paint.ANTI_ALIAS_FLAG);red.setColor(0xffe92b34);
                        cv.drawRoundRect(0,15,96,81,16,16,red);
                        Path tri=new Path();tri.moveTo(38,32);tri.lineTo(65,48);tri.lineTo(38,64);tri.close();
                        red.setColor(Color.WHITE);cv.drawPath(tri,red);
                    }
                    java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();
                    bm.compress(Bitmap.CompressFormat.PNG,100,out);
                    png=android.util.Base64.encodeToString(out.toByteArray(),android.util.Base64.NO_WRAP);
                }catch(RuntimeException ignored){}
                row.put(png);rows.put(row);
            }
            String json=rows.toString();
            if(!json.equals(favoriteJson)){favoriteJson=json;favoriteVersion=UUID.randomUUID().toString();}
        }
        int editing=-1;
        Intent launchFor(String pkg){
            PackageManager pm=getPackageManager();
            Intent i=pm.getLeanbackLaunchIntentForPackage(pkg);
            return i!=null?i:pm.getLaunchIntentForPackage(pkg);
        }
        String snapshotKey="";
        void loadFav(){
            org.json.JSONArray stamp=new org.json.JSONArray();
            PackageManager pm=getPackageManager();
            for(int n=0;n<5;n++){
                String pkg=getPreferences(0).getString("slot"+n,defaults[n]);
                fav[n]=pkg;badges[n]=null;stamp.put(pkg);
                caption[n]=pkg.equals(yt)?"YouTube":"Add app";
                if(pkg.isEmpty())continue;
                try{
                    PackageInfo app=pm.getPackageInfo(pkg,0);
                    ApplicationInfo ai=app.applicationInfo;stamp.put(app.lastUpdateTime);
                    if(ai.enabled){
                        badges[n]=pm.getApplicationIcon(ai);
                        caption[n]=pkg.equals(yt)?"YouTube":pkg.equals("com.android.vending")?"Play Store":pkg.equals("com.softwinner.TvdFileManager")?"File Manager":pm.getApplicationLabel(ai).toString();
                    }
                }catch(Exception ignored){}
            }
            for(int i=0;i<5;i++){stamp.put(caption[i]);stamp.put(badges[i]!=null);}
            String k=stamp.toString();
            if(!snapshotKey.equals(k)){publishFavorites();snapshotKey=k;}
            invalidate();
        }
        void edit(int n){
            editing=n;last=8+n;panel(1);refresh();
        }
        void favorite(int n){
            if(fav[n].isEmpty()){edit(n);return;}
            try{
                Intent app=launchFor(fav[n]);
                if(app!=null){startActivity(app.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));return;}
                if(fav[n].equals(yt)){
                    startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("market://details?id="+yt)).setPackage("com.android.vending").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));return;
                }
            }catch(Exception ignored){toast("App unavailable");}
            edit(n);
        }
        void assign(){
            String id=apps.get(pos);
            String pkg=id.equals("clear")?"":id.equals("yt")?yt:ComponentName.unflattenFromString(id).getPackageName();
            SharedPreferences.Editor prefs=getPreferences(0).edit();
            if(!pkg.isEmpty())for(int n=0;n<5;n++)if(n!=editing&&pkg.equals(fav[n])){
                prefs.putString("slot"+n,fav[editing]);break;
            }
            prefs.putString("slot"+editing,pkg).apply();
            loadFav();toast(pkg.isEmpty()?"Shortcut removed":"Pinned "+caption[editing]);back();
        }
        void drawFavorites(Canvas c){
            for(int n=0;n<5;n++){
                int x=70+n*231,y=346;
                boolean on=pos==8+n;
                int fg=on?0xff000000:white;
                boolean vacant=fav[n].isEmpty();
                if(on)box(c,x-4,y-4,222,131,white);
                if(vacant&&!on){
                    box(c,x,y,214,123,0xff202020);
                    p.setColor(0xffbbbbbb);p.setStrokeWidth(4);
                    c.drawLine(x+90,y+61,x+124,y+61,p);c.drawLine(x+107,y+44,x+107,y+78,p);
                    continue;
                }
                box(c,x,y,214,123,on?mint:0xff202020);
                if(badges[n]!=null){
                    Drawable icon=badges[n];icon.setBounds(x+75,y+11,x+139,y+75);icon.draw(c);
                }else if(yt.equals(fav[n])){
                    p.setColor(0xffe92b34);c.drawRoundRect(x+71,y+20,x+143,y+69,12,12,p);
                    Path t=new Path();t.moveTo(x+100,y+33);t.lineTo(x+120,y+44);t.lineTo(x+100,y+56);t.close();p.setColor(white);c.drawPath(t,p);
                }else{
                    p.setColor(on?fg:mint);p.setStrokeWidth(4);
                    c.drawLine(x+88,y+44,x+126,y+44,p);c.drawLine(x+107,y+25,x+107,y+63,p);
                }
                p.setTypeface(Typeface.DEFAULT_BOLD);p.setTextSize(23);
                String label=android.text.TextUtils.ellipsize(caption[n],new android.text.TextPaint(p),192,android.text.TextUtils.TruncateAt.END).toString();
                text(c,label,x+107-Math.round(p.measureText(label)/2),y+105,23,fg,true);
            }
        }
        int favColumn=0;
        void moveHome(int k){
            if(pos>=8){
                if(k==21&&pos>8)pos--;
                if(k==22&&pos<12)pos++;
                favColumn=pos-8;
                if(k==20)pos=Math.round(favColumn*.75f);
            }else{
                if(k==19){
                    if(pos>=4)pos-=4;
                    else pos=8+(Math.round(favColumn*.75f)==pos?favColumn:Math.round(pos*4f/3));
                }else if(k==20&&pos<4)pos+=4;
                else if(k==21&&pos%4>0)pos--;
                else if(k==22&&pos%4<3)pos++;
            }
            invalidate();
        }
        void refresh(){
            apps.clear();labels.clear();icons.clear();
            PackageManager pm=getPackageManager();
            for(String cat:new String[]{Intent.CATEGORY_LEANBACK_LAUNCHER,Intent.CATEGORY_LAUNCHER})
                for(ResolveInfo r:pm.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(cat),0)){
                    ActivityInfo a=r.activityInfo;
                    String id=new ComponentName(a.packageName,a.name).flattenToString();
                    if(a.packageName.equals(getPackageName())||apps.contains(id)||!a.exported)continue;
                    apps.add(id);labels.add(r.loadLabel(pm).toString());icons.add(r.loadIcon(pm));
                }
            if(editing>=0&&!fav[editing].isEmpty()){apps.add(0,"clear");labels.add(0,"Remove pin");icons.add(0,getDrawable(android.R.drawable.ic_menu_delete));}
            if(!lab&&editing>=0&&launchFor(yt)==null){apps.add("yt");labels.add("YouTube · Store");icons.add(getPackageManager().getDefaultActivityIcon());}
            if(mode==1)pos=Math.max(0,Math.min(pos,apps.size()-1));
            invalidate();
        }
        void start(String id){
            if(lab){
                if(id.equals(targets[0])){pickMovie();return;}
                if(id.equals(targets[1])||id.equals(proj)){shell.launch(android.provider.Settings.ACTION_DISPLAY_SETTINGS);return;}
                if(id.equals(targets[2])){shell.launch(android.provider.Settings.ACTION_INTERNAL_STORAGE_SETTINGS);return;}
                if(id.equals(targets[5])){shell.launch(android.provider.Settings.ACTION_SETTINGS);return;}
            }
            try{startActivity(new Intent(Intent.ACTION_MAIN).setComponent(ComponentName.unflattenFromString(id)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED));}
            catch(Exception e){Toast.makeText(getContext(),lab?"Unavailable in Aster Lab":"Unavailable on this projector",0).show();}
        }
        String[] tools={"Wi-Fi","Bluetooth","Projection","Audio","Phone","Performance","Miracast","Keyboard","System","Original home","Play Store","Power"};
        String[] audio={"Original","Dialogue","Cinema","Music","Night"};
        String[] notes={"Unprocessed audio","Reduce low frequencies for clearer speech","Emphasise low mids and speech","Gentle bass and treble contour","Limit loud peaks for evening listening"};
        long frames,slow;
        void panel(int m){if(m!=1)editing=-1;mode=m;pos=m==0?8:0;if(m>=8)shell.refresh();invalidate();}
        void openTool(){
            if(mode==4){tone(pos);invalidate();return;}
            if(mode==5){
                if(direct!=null){
                    direct.shutdown();direct=null;getPreferences(0).edit().remove("pin").remove("proPin").remove("proToken").putBoolean("remote",false).apply();
                }else enableRemote();
                invalidate();return;
            }
            if(mode==6){invalidate();return;}
            if(lab){
                if(pos==6){shell.launch(android.provider.Settings.ACTION_DISPLAY_SETTINGS);return;}
                if(pos==9){shell.launch(android.provider.Settings.ACTION_HOME_SETTINGS);return;}
                if(pos==10){shell.launch(android.provider.Settings.ACTION_MANAGE_APPLICATIONS_SETTINGS);return;}
                if(pos==11){shell.launch(android.provider.Settings.ACTION_SETTINGS);return;}
            }
            switch(pos){
                case 0:panel(10);break;
                case 1:panel(11);break;
                case 2:panel(8);break;
                case 3:panel(4);break;
                case 4:panel(5);break;
                case 5:panel(6);break;
                case 6:start("com.softwinner.miracastReceiver/.Miracast");break;
                case 7:panel(12);break;
                case 8:panel(14);break;
                case 9:shell.vendor();break;
                case 10:start(targets[7]);break;
                case 11:panel(13);break;
            }
        }
        void drawPanel(Canvas c){
            c.drawColor(0xff000000);
            text(c,"✦  A S T E R     /     "+new String[]{"Control center","Audio","Phone remote","Performance"}[mode-3],74,84,34,mint,true);
            if(mode<=4){
                String[] rows=mode==3?tools:audio;
                for(int i=0;i<rows.length;i++){
                    int x=70+i%4*288,y=155+i/4*135;
                    box(c,x,y,270,116,i==pos?mint:0xff292929);
                    text(c,rows[i],x+24,y+68,27,i==pos?0xff000000:white,true);
                }
                if(mode==4){
                    text(c,"Selected   ·   "+sound,74,500,28,mint,true);
                    text(c,notes[pos],74,550,25,white,false);
                    text(c,"Applies to supported Android output. HDMI may bypass effects.",74,596,22,0xffcecece,false);
                }else text(c,"Audio   ·   "+sound+"           Phone   ·   "+(direct==null?"Off":"On"),74,600,25,mint,false);
            }else if(mode==5){
                text(c,direct==null?"Remote is off":lab?"Open on your computer after forwarding port 8788":"Open on your phone over the same Wi-Fi",74,184,32,white,true);
                if(direct!=null){
                    text(c,"http://"+direct.address,74,270,48,mint,true);
                    text(c,"Pairing code    "+direct.pin,74,362,46,white,true);
                    if(direct.qr!=null)c.drawBitmap(direct.qr,980,172,null);
                    text(c,direct.connected()?(direct.bridge?"Connected   /   Full remote":"Connected   /   Aster"):"Ready to pair",780,90,23,mint,true);
                    text(c,lab?"Use Home to return from another app. Volume and playback stay available.":"Use the same remote in other apps while the Mac helper is online.",74,442,26,white,false);
                    text(c,lab?"Local emulator only. Turning off clears the code.":"Use on trusted Wi-Fi only. Turning off clears the code.",74,490,24,white,false);
                }
                text(c,direct==null?"OK   Start remote":"OK   Stop remote and forget phones",74,592,26,mint,true);
                removeCallbacks(tick);postDelayed(tick,2000);
            }else{
                ActivityManager.MemoryInfo mem=new ActivityManager.MemoryInfo();
                ((ActivityManager)getSystemService(ACTIVITY_SERVICE)).getMemoryInfo(mem);
                PowerManager pm=(PowerManager)getSystemService(POWER_SERVICE);
                String[] status={"RAM available     "+mem.availMem/1048576+" / "+mem.totalMem/1048576+" MB",
                    "Storage free     "+getFilesDir().getUsableSpace()/1048576+" MB",
                    "Thermal status     "+new String[]{"Normal","Light","Moderate","Severe","Critical","Emergency","Shutdown"}[Math.max(0,Math.min(6,pm.getCurrentThermalStatus()))],
                    "Aster frames     "+frames+"     /     Over 17 ms     "+slow,
                    "Display     "+getWidth()+" × "+getHeight()+"     /     "+Math.round(getWindowManager().getDefaultDisplay().getRefreshRate())+" Hz",
                    "Casting     Open CastBay and press Down during playback for stats"};
                for(int i=0;i<status.length;i++)text(c,status[i],74,186+i*74,27,i%2==0?mint:white,false);
                removeCallbacks(tick);postDelayed(tick,3000);
            }
            text(c,"Back   Return",74,673,22,0xffbbbbbb,false);
        }
        void back(){editing=-1;if(mode==6){mode=3;pos=5;invalidate();return;}if(mode!=0){mode=0;pos=last;invalidate();}}
        void select(){
            if(mode>=8){shell.choose();return;}if(mode==7){panel(2);return;}if(mode==0&&pos>=8)favorite(pos-8);
            else if(mode>=3)openTool();
            else if(mode==0&&pos>=5){last=pos;panel(pos-2);}
            else if(mode==2)panel(lab?8:9);
            else if(mode==1){if(!apps.isEmpty()){if(editing>=0)assign();else start(apps.get(pos));}}
            else if(pos==3||pos==4){last=pos;panel(pos==3?1:8);if(mode==1)refresh();}
            else start(targets[pos]);
            invalidate();
        }
        public boolean onKeyDown(int k,KeyEvent e){
            if(mode>=8&&shell.key(k,e))return true;
            if(k==82&&mode==0&&pos>=8){edit(pos-8);return true;}
            if(k==82){last=5;panel(3);return true;}
            if(mode==0&&k>=19&&k<=22){moveHome(k);return true;}
            int n=mode==3?12:mode==4?5:mode==1?apps.size():1;
            switch(k){
                case 23:case 66:case 96:if(e.getRepeatCount()==0)select();return true;
                case 19:if(pos>=4)pos-=4;break;
                case 20:if((pos/4+1)*4<n)pos=Math.min(n-1,pos+4);break;
                case 21:if(pos>0)pos--;break;
                case 22:if(pos+1<n)pos++;break;
                default:return super.onKeyDown(k,e);
            }
            invalidate();return true;
        }
        int savedFit=Math.max(85,Math.min(100,getPreferences(0).getInt("smartFit",100)));
        int trial=90;
        // Tenths of a degree, positive clockwise.
        int savedAngle=clampAngle(getPreferences(0).getInt("pictureAngle",0));
        int trialAngle=savedAngle;
        boolean hardwareSeat=getPreferences(0).getBoolean("hardwareSeat",false);
        String savedFrame=getPreferences(0).getString("seatFrame","");
        String trialFrame="",trialModel="",savedModel=getPreferences(0).getString("seatModel","");
        Matrix frameMatrix(String frame){
            if(frame==null||!frame.matches("[0-9]{1,4}(,[0-9]{1,4}){7}"))return null;
            String[] fields=frame.split(",");
            float[] dst=new float[8];
            for(int i=0;i<8;i++){
                dst[i]=Integer.parseInt(fields[i]);
                if(dst[i]>(i%2==0?1280:720))return null;
            }
            // Keep all corners in order and reject folded or very small frames.
            for(int i=0;i<8;i+=2){
                int j=(i+2)%8,k=(i+4)%8;
                float cross=(dst[j]-dst[i])*(dst[k+1]-dst[j+1])-(dst[j+1]-dst[i+1])*(dst[k]-dst[j]);
                if(cross<160000)return null;
            }
            Matrix matrix=new Matrix();
            float[] src={0,0,1280,0,1280,720,0,720};
            return matrix.setPolyToPoly(src,0,dst,0,4)?matrix:null;
        }
        // Map the saved launcher canvas into chart coordinates, excluding
        // temporary previews. Hardware correction is applied downstream.
        String homeCorners(){
            if(hardwareSeat)return "";
            Matrix m=frameMatrix(savedFrame);
            if(m!=null)m.preScale(savedFit/100f,savedFit/100f,640,360);
            else{
                if(savedFit==100&&savedAngle==0)return "";
                m=new Matrix();
                m.setRotate(savedAngle/10f,640,360);
                float scale=Math.min(savedFit/100f,rotationLimit(savedAngle,1280,720));
                m.preScale(scale,scale,640,360);
            }
            float[] corners={0,0,1280,0,1280,720,0,720};
            m.mapPoints(corners);
            StringBuilder out=new StringBuilder();
            for(float v:corners){
                if(out.length()>0)out.append(',');
                out.append(Math.round(v));
            }
            return out.toString();
        }
        void previewFrame(String frame,String model){
            if(frameMatrix(frame)==null)return;
            trialFrame=frame;
            trialModel=model!=null&&model.matches("[0-9.,-]{1,340}")?model:"";
            trialAngle=0;
            trial=100;
            panel(16);
        }
        Matrix pictureMatrix(){
            if(mode==2||mode==7||mode==9||getWidth()==0||getHeight()==0)return null;
            if(hardwareSeat&&mode!=16)return null;
            Matrix matrix=frameMatrix(mode==16?trialFrame:savedFrame);
            if(matrix==null)return null;
            float scale=(mode==16?trial:savedFit)/100f;
            matrix.preScale(scale,scale,640,360);
            matrix.preScale(1280f/getWidth(),720f/getHeight());
            matrix.postScale(getWidth()/1280f,getHeight()/720f);
            return matrix;
        }
        int clampAngle(int value){return Math.max(-250,Math.min(250,value));}
        int pictureAngle(){
            if(mode==2||mode==7||mode==9)return 0;
            return mode==16?trialAngle:(hardwareSeat?0:savedAngle);
        }
        float rotationLimit(int angle,float width,float height){
            if(angle==0||width<=0||height<=0)return 1;
            double radians=Math.toRadians(angle/10.0);
            double cos=Math.cos(radians),sin=Math.abs(Math.sin(radians));
            return (float)Math.min(width/(width*cos+height*sin),height/(height*cos+width*sin));
        }
        void rotatePicture(int angle,boolean save){
            if(mode!=16){trial=savedFit;panel(16);}
            trialFrame="";
            trialAngle=clampAngle(angle);
            fit(trial,save);
        }
        int factoryZoom;
        int initialFit(){
            if(savedFit!=100)return savedFit;
            return factoryZoom==0?90:Math.min(100,Math.round(9000f/factoryZoom));
        }
        float fitScale(){
            // Calibration frames must always cover the entire projector output.
            if(mode==2||mode==7||mode==9)return 1;
            float size=(mode==16?trial:(hardwareSeat?100:savedFit))/100f;
            return Math.min(size,rotationLimit(pictureAngle(),getWidth(),getHeight()));
        }
        void fit(int n,boolean save){
            if(mode!=16){trialAngle=savedAngle;trialFrame=savedFrame;trialModel=savedModel;}
            trial=Math.max(85,Math.min(100,n));
            if(save){
                savedFit=trial;
                savedAngle=trialAngle;
                savedFrame=trialFrame; savedModel=savedFrame.isEmpty()?"":trialModel;
                getPreferences(0).edit().putInt("smartFit",savedFit).putInt("pictureAngle",savedAngle).putString("seatFrame",savedFrame).putString("seatModel",savedModel).apply();
                panel(0);
            }else if(mode==16)invalidate();else panel(16);
        }
        void fitView(Canvas c){
            grid(c);
            if(!trialFrame.isEmpty()){
                box(c,270,260,740,200,0xff161616);
                text(c,"Seat alignment   ·   16:9",330,337,38,white,true);
                text(c,"OK   Save for Aster      Back   Cancel",330,407,29,mint,true);
                return;
            }
            if(trialAngle!=0){
                box(c,286,258,708,204,0xff161616);
                text(c,"Rotation   "+(trialAngle/10f)+"°    ·    Width   "+Math.round(fitScale()*100)+"%",331,337,37,white,true);
                text(c,"↑ ↓   Rotate     OK   Save     Back   Cancel",331,409,26,mint,true);
                return;
            }
            box(c,254,217,772,286,0xff161616);
            text(c,"S M A R T F I T     /     P R E V I E W",306,273,24,mint,true);
            text(c,trial+"%",302,371,76,white,true);
            text(c,factoryZoom>0?"Factory zoom  "+factoryZoom+"%":"Aster size only",596,326,28,white,true);
            text(c,factoryZoom>0?"Est. width  "+Math.round(factoryZoom*trial/100f)+"%":((100-trial)/2f)+"% margin per side",596,365,23,mint,false);
            text(c,"←  →   Size      OK   Save for Aster      Back   Cancel",306,442,24,white,true);
            text(c,"Menu   Play a local video at this size",306,490,23,0xffbbbbbb,false);
        }
        public boolean onTouchEvent(MotionEvent e){
            float cx=getWidth()/2f,cy=getHeight()/2f;
            float xOffset=(e.getX()-cx)/fitScale(),yOffset=(e.getY()-cy)/fitScale();
            double radians=Math.toRadians(pictureAngle()/10.0);
            float fx=cx+(float)(xOffset*Math.cos(radians)+yOffset*Math.sin(radians));
            float fy=cy+(float)(yOffset*Math.cos(radians)-xOffset*Math.sin(radians));
            Matrix matrix=pictureMatrix();
            if(matrix!=null){
                Matrix inverse=new Matrix();
                if(!matrix.invert(inverse))return true;
                float[] relative={e.getX(),e.getY()};
                inverse.mapPoints(relative);
                fx=relative[0];fy=relative[1];
            }
            if(fx<0||fy<0||fx>=getWidth()||fy>=getHeight())return true;
            if(e.getAction()==1){
                if(mode>=8){shell.tap((int)(fx*1280/getWidth()),(int)(fy*720/getHeight()));return true;}
                if(mode>=3){
                    int tx=(int)(fx*1280/getWidth())-70,ty=(int)(fy*720/getHeight())-155;
                    int j=tx/288+ty/135*4;
                    if(mode<=4&&tx>=0&&tx<1152&&ty>=0&&j<(mode==3?12:5)){pos=j;select();}
                    else if(mode==5&&ty>390&&ty<460)select();
                    return true;
                }
                int x=(int)(fx*1280/getWidth())-70,y=(int)(fy*720/getHeight())-(mode==0?492:180);
                if(mode==0&&x>=0&&x<1138&&x%231<214&&y>=-146&&y< -23){pos=8+x/231;select();}
                else if(mode==2)select();
                else if(x>=0&&x<1152&&y>=0&&y<(mode==0?162:426)){
                    int j=x/288+y/(mode==0?86:142)*4+(mode==1?pos/12*12:0);
                    if(j<(mode==0?8:apps.size())){pos=j;select();}
                }
            }return true;
        }
        String detail=getPreferences(0).getString("detail","");
        final android.util.LruCache<String,Bitmap> letters=new android.util.LruCache<String,Bitmap>(2048){
            protected int sizeOf(String k,Bitmap b){return 1+b.getByteCount()/1024;}
        };
        void profile(String levels){
            detail=levels;getPreferences(0).edit().putString("detail",levels).apply();
            letters.evictAll();invalidate();
        }
        void chart(Canvas c){
            c.drawColor(Color.BLACK);
            p.setStyle(Paint.Style.FILL);
            p.setColor(0xff00ccff);
            c.drawRect(0,0,1280,14,p);c.drawRect(0,706,1280,720,p);
            c.drawRect(0,0,14,720,p);c.drawRect(1266,0,1280,720,p);
            for(int j=0;j<9;j++)for(int i=0;i<16;i++){
                int x=i*80,y=j*80;
                p.setColor(0xff222222);c.drawRect(x+16,y+16,x+65,y+65,p);
                p.setColor(0xffdddddd);
                c.save();c.rotate(6,x+40,y+40);c.drawRect(x+19,y+19,x+40,y+61,p);c.restore();
                for(int b=0;b<3;b++)c.drawRect(x+49+b*5,y+21,x+51+b*5,y+40,p);
                for(int b=0;b<3;b++)c.drawRect(x+48,y+46+b*5,x+64,y+48+b*5,p);
            }
        }
        int detailCell(float x,float y){
            Matrix matrix=pictureMatrix();
            if(matrix!=null){
                float[] pt={x*getWidth()/1280f,y*getHeight()/720f};
                matrix.mapPoints(pt);
                return Math.max(0,Math.min(8,(int)(pt[1]*9/getHeight())))*16+Math.max(0,Math.min(15,(int)(pt[0]*16/getWidth())));
            }
            float f=fitScale();
            double radians=Math.toRadians(pictureAngle()/10.0);
            double dx=(x-640)*f,dy=(y-360)*f;
            int col=(int)((640+dx*Math.cos(radians)-dy*Math.sin(radians))/80);
            int row=(int)((360+dx*Math.sin(radians)+dy*Math.cos(radians))/80);
            return Math.max(0,Math.min(8,row))*16+Math.max(0,Math.min(15,col));
        }
        void text(Canvas c,String s,int x,int y,int size,int color,boolean bold){
            p.setColor(color);p.setTextSize(size);p.setTypeface(bold?Typeface.DEFAULT_BOLD:Typeface.DEFAULT);
            if(detail.length()!=144||mode==2||mode==7||size>55||!front){c.drawText(s,x,y,p);return;}
            int cell=detailCell(x+p.measureText(s)/2,y-size/2f);
            int boost=detail.charAt(cell)-48;
            if(boost<=0){c.drawText(s,x,y,p);return;}
            String key=color+"/"+size+"/"+bold+"/"+boost+"/"+s;
            Bitmap glyph=letters.get(key);
            if(glyph==null){
                int w=(int)Math.ceil(p.measureText(s))+12,h=2*size+12;
                glyph=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
                Canvas tmp=new Canvas(glyph);
                p.setStyle(Paint.Style.FILL_AND_STROKE);p.setStrokeWidth(.09f*boost);
                tmp.drawText(s,6,size+6,p);
                p.setStyle(Paint.Style.FILL);p.setStrokeWidth(1);
                int[] buf=new int[w*h];glyph.getPixels(buf,0,w,0,0,w,h);
                int[] out=buf.clone();
                for(int z=w+1;z<buf.length-w-1;z++){
                    int a=buf[z]>>>24;
                    if(a==0||a==255)continue;
                    int residual=a-((buf[z-1]>>>24)+(buf[z+1]>>>24)+(buf[z-w]>>>24)+(buf[z+w]>>>24))/4;
                    int alpha=Math.max(0,Math.min(255,a+Math.max(-30,Math.min(30,residual*boost/12))));
                    out[z]=(alpha<<24)|(color&0xffffff);
                }
                glyph.setPixels(out,0,w,0,0,w,h);letters.put(key,glyph);
            }
            c.drawBitmap(glyph,x-6,y-size-6,null);
        }
        void box(Canvas c,int x,int y,int w,int h,int color){
            p.setColor(color);c.drawRoundRect(x,y,x+w,y+h,16,16,p);
        }
        void grid(Canvas c){
            c.drawColor(Color.BLACK);
            p.setStrokeWidth(2);
            for(int i=0;i<=16;i++){p.setColor(i==8?mint:0xff999999);c.drawLine(i*80,0,i*80,720,p);}
            for(int i=0;i<=9;i++)c.drawLine(0,i*80,1280,i*80,p);
            p.setStyle(Paint.Style.STROKE);p.setColor(white);p.setStrokeWidth(5);c.drawRect(3,3,1277,717,p);c.drawCircle(640,360,280,p);
            p.setColor(mint);c.drawRect(24,24,1256,696,p);c.drawLine(0,360,1280,360,p);p.setStyle(Paint.Style.FILL);
            for(int i=0;i<4;i++)text(c,""+(i+1),i%2==0?42:1210,i<2?65:683,32,white,true);
            if(mode==16)return;
            box(c,320,300,640,120,0xff161616);
            text(c,lab?"OK    Picture preview":"OK    Fine-tune by eye",365,352,29,mint,true);
            text(c,lab?"Check the border, then press OK to return":"Adjust the white frame from your seat",365,391,22,white,false);
        }
        Runnable tick=new Runnable(){public void run(){invalidate();}};
        void pairCard(Canvas c){
            if(direct==null)return;
            if(direct.connected()){
                text(c,"●   Phone connected",846,66,22,mint,true);
                return;
            }
            box(c,724,95,486,232,0xf5161616);
            if(lab){
                text(c,"ASTER LAB    /    LOCAL REMOTE",755,147,21,mint,true);
                text(c,direct.address,755,195,28,white,false);
                text(c,direct.address.startsWith("127.")?direct.pin:"Starting…",755,269,48,white,true);
                return;
            }
            if(direct.qr!=null)c.drawBitmap(direct.qr,741,112,null);
            text(c,"PAIR PHONE",961,144,21,mint,true);
            text(c,"Scan on Wi-Fi",961,182,23,white,false);
            text(c,direct.qr==null?"Waiting…":direct.pin,959,237,43,white,true);
            text(c,direct.address,961,281,18,0xffcecece,false);
        }
        Runnable fade=new Runnable(){public void run(){level=-1;invalidate();}};
        protected void onDraw(Canvas c){
            c.drawColor(Color.BLACK);
            c.save();
            Matrix matrix=pictureMatrix();
            if(matrix!=null)c.concat(matrix);
            else{
                c.rotate(pictureAngle()/10f,getWidth()/2f,getHeight()/2f);
                c.scale(fitScale(),fitScale(),getWidth()/2f,getHeight()/2f);
            }
            c.clipRect(0,0,getWidth(),getHeight());
            content(c);
            if(level>=0){
                box(c,370,598,540,88,0xff161616);
                text(c,"Volume   "+level+" / "+maxVolume,398,652,25,white,true);
                box(c,614,634,264,14,0xff606060);
                if(level>0)box(c,614,634,264*level/maxVolume,14,mint);
            }
            c.restore();
        }
        void content(Canvas c){
            c.scale(getWidth()/1280f,getHeight()/720f);
            if(mode==16){fitView(c);return;}if(mode>=8){shell.draw(c);return;}if(mode==7){chart(c);return;}if(mode==2){grid(c);return;}if(mode>=3){drawPanel(c);return;}
            c.drawColor(0xff000000);
            if(mode==0){
                boolean invite=direct!=null&&!direct.connected();
                String title=pos<8?titles[pos]:fav[pos-8].isEmpty()?"Pin a favorite":caption[pos-8];
                p.setTypeface(Typeface.DEFAULT_BOLD);p.setTextSize(invite?51:62);
                text(c,android.text.TextUtils.ellipsize(title,new android.text.TextPaint(p),invite?624:1000,android.text.TextUtils.TruncateAt.END).toString(),70,204,invite?51:62,white,true);
                text(c,pos<8?sub[pos]:badges[pos-8]==null&&fav[pos-8].equals(yt)?"Get YouTube for Android TV on Google Play":badges[pos-8]==null?"Press OK to choose an app for slot "+(pos-7):"OK   Open app      Menu   Change shortcut",73,253,invite?24:27,white,false);
                pairCard(c);
                int count=0;for(String id:fav)if(!id.isEmpty())count++;
                text(c,"FAVORITES    "+count+" / 5",72,320,22,mint,true);
                drawFavorites(c);
            } else text(c,editing<0?"All apps":"Choose app for slot "+(editing+1),70,143,48,white,true);
            text(c,"✦  A S T E R    O S",72,68,27,mint,true);
            text(c,android.text.format.DateFormat.format("HH:mm",new Date()).toString(),1125,68,28,white,true);
            int base=mode==1?pos/12*12:0;
            for(int i=base;i<(mode==0?8:Math.min(base+12,apps.size()));i++){
                int x=70+i%4*288,y=(mode==0?492:180)+(i-base)/4*(mode==0?86:142);
                if(mode==0){c.save();c.clipRect(x-6,y-6,x+280,y+82);}
                boolean on=i==pos;
                int fg=on?0xff000000:white;
                if(on)box(c,x-5,y-5,284,mode==0?86:134,white);
                box(c,x,y,274,mode==0?76:124,on?mint:0xff292929);
                if(mode==0){
                    y-=24; if(i==3){for(int j=0;j<4;j++){p.setColor(fg);c.drawRect(x+25+j%2*19,y+46+j/2*19,x+40+j%2*19,y+61+j/2*19,p);}}
                    else if(i==1||i==7){
                        p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(3);p.setColor(fg);
                        if(i==1){c.drawRoundRect(x+20,y+44,x+62,y+73,4,4,p);c.drawLine(x+31,y+82,x+41,y+66,p);c.drawLine(x+41,y+66,x+51,y+82,p);}
                        else{c.drawRoundRect(x+29,y+41,x+54,y+84,5,5,p);c.drawLine(x+38,y+78,x+45,y+78,p);}
                        p.setStyle(Paint.Style.FILL);
                    }else text(c,sym[i],x+22,y+76,40,fg,false);
                }else{Drawable d=icons.get(i);d.setBounds(x+15,y+34,x+71,y+90);d.draw(c);}
                String label=mode==0?names[i]:labels.get(i);
                p.setTextSize(26);p.setTypeface(Typeface.DEFAULT_BOLD);
                int size=(int)Math.min(26,26*182/Math.max(1,p.measureText(label)));
                if(size<18){size=18;p.setTextSize(size);label=label.substring(0,p.breakText(label,true,158,null))+"…";}
                text(c,label,x+80,y+71,size,fg,true);if(mode==0)c.restore();
            }
            text(c,mode==0?(pos>=8?"Menu   Edit favorite     ·     OK   Select":"↑   Favorites     ·     OK   Open"):"Back   Home        "+(pos/12+1)+" / "+Math.max(1,(apps.size()+11)/12),72,697,21,0xffbbbbbb,false);
            removeCallbacks(tick);
            if(front){
                long next=60000-System.currentTimeMillis()%60000;
                if(mode==0&&direct!=null&&direct.connected())next=Math.min(next,Math.max(500,32500-(SystemClock.elapsedRealtime()-direct.lastSeen)));
                postDelayed(tick,next);
            }
        }
    }
}

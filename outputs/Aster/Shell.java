package local.aster.tv;
import android.graphics.*;
import android.view.*;
import android.content.*;
import android.net.*;
import android.net.wifi.*;
import android.bluetooth.*;
import android.os.*;
import android.provider.Settings;
import org.json.*;
import java.util.*;

/** Projector controls. Changes stay in memory until a separate confirmation. */
final class Shell {
    final Home h;
    final Home.Deck d;
    final int ink=0xff000000,cyan=0xff8df4dc,white=0xfffafafa,dim=0xffbbbbbb;
    final String[] edge={"Top wider","Bottom wider","Left taller","Right taller"};
    static final int[][] pair={{0,2},{4,6},{1,7},{3,5}};
    String title="",headline="",hint="",status="",info="",warning="";
    String[] items={};
    int[] base,delta=new int[8];
    int size=2,revision;
    boolean confirm,busy;
    String tilt="";
    String[] profiles={};
    Shell(Home home){h=home;d=h.deck;}
    void menu(String a,String b,String c,String... rows){title=a;headline=b;hint=c;items=rows;}
    void refresh(){
        revision++;confirm=false;status="";info="";warning="";
        if(d.mode<8)return;
        d.pos=0;
        switch(d.mode){
          case 8:
            if(d.lab){
                menu("Alignment","Picture preview","Aster Lab","SmartFit","Test grid","Phone scan chart");
                info="Test image size and patterns here. Four-corner correction requires the projector.";
                break;
            }
            checkZoom(revision);
            menu("Alignment","Picture shape","Start from your usual seat.","Fine-tune by eye","SmartFit","Test grid","Phone scan chart","Saved positions","Factory controls");
            info="Check the white frame first. A tilted camera can hide a wider edge. Use the phone for scans and saved positions.";break;
          case 16:
            if(!d.lab&&d.factoryZoom==0)checkZoom(revision);
            break;
          case 9:
            Arrays.fill(delta,0);base=null;size=2;
            menu("Alignment","Fine-tune by eye","","Top wider","Bottom wider","Left taller","Right taller","Step","Apply","Discard");
            status="Reading the current corners…";read();break;
          case 15:
            menu("Saved positions","Your profiles","Saved on your Mac","Refresh");
            profiles=new String[0];info="Reading saved positions…";loadProfiles();break;
          case 10:
            ConnectivityManager cm=(ConnectivityManager)h.getSystemService(Context.CONNECTIVITY_SERVICE);
            Network n=cm.getActiveNetwork();
            NetworkCapabilities caps=n==null?null:cm.getNetworkCapabilities(n);
            boolean wifi=caps!=null&&caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI);
            menu("Wi-Fi",wifi?"Wi-Fi connected":caps==null?"Offline":"Other network",
                 caps==null?"No active connection":caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)?"Internet available":"Internet unverified",
                 "Network details","Join or change network","Phone remote","Refresh");
            if(wifi)try{
                WifiInfo w=((WifiManager)h.getApplicationContext().getSystemService(Context.WIFI_SERVICE)).getConnectionInfo();
                if(w!=null)info=w.getFrequency()+" MHz     /     "+w.getRssi()+" dBm     /     "+w.getLinkSpeed()+" Mbps";
            }catch(Exception ignored){}
            if(n!=null){
                LinkProperties l=cm.getLinkProperties(n);
                if(l!=null)for(LinkAddress a:l.getLinkAddresses())if(a.getAddress() instanceof java.net.Inet4Address)info+="   IP "+a.getAddress().getHostAddress();
            }
            if(info.isEmpty())info="Join the same Wi-Fi as your phone and Mac to use the full remote.";
            break;
          case 11:
            BluetoothAdapter bt=BluetoothAdapter.getDefaultAdapter();
            boolean on=false;
            try{
                on=bt!=null&&bt.isEnabled();
                if(on)for(BluetoothDevice a:bt.getBondedDevices()){
                    if(!info.isEmpty())info+="   ·   ";
                    info+=a.getName()==null?"Paired device":a.getName();
                }
            }catch(SecurityException e){info="Open device settings to view paired accessories.";}
            menu("Bluetooth",on?"Bluetooth on":"Bluetooth off","Paired accessories","Device settings","Audio profiles","Refresh");
            if(info.isEmpty())info=on?"No paired accessories found.":"Open device settings to enable Bluetooth and pair a speaker.";
            break;
          case 12:
            String id=Settings.Secure.getString(h.getContentResolver(),Settings.Secure.DEFAULT_INPUT_METHOD);
            menu("Keyboard",id!=null&&id.startsWith(h.getPackageName()+"/")?"Aster Keyboard":"System keyboard",
                "Choose how you type.","Try Aster Keyboard","Enable a keyboard","Choose keyboard","Test current keyboard");
            info="Try the local English keyboard before switching. Enable it in Android settings, then choose it as the input method. Your current keyboard stays available.";break;
          case 13:
            menu("Power","Standby","Keep your place.","Return home","Sleep projector");
            info="Sleep sends the Android standby key through the Mac. Use the physical power button to wake the projector. The fan and light follow the factory firmware.";break;
          case 14:
            menu("System","Aster OS 6.12","Android "+Build.VERSION.RELEASE+"   ·   "+Build.MODEL,"Performance","Default Home","Recovery","Android settings","Factory settings");
            if(d.lab)menu("System","Aster Lab","Android "+Build.VERSION.RELEASE+"   ·   "+Build.MODEL,"Performance","Default Home","Manage apps","Android settings");
            ComponentName home=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).resolveActivity(h.getPackageManager());
            info=home!=null&&h.getPackageName().equals(home.getPackageName())?"Aster is your default Home. Press Home from any app to return.":"Choose Aster OS as the default Home to return here on startup.";
            break;
        }
        d.invalidate();
    }
    void vendor(){
        new Thread(()->{
            Bridge.press(h,"allowvendor");
            d.post(()->{if(h.front&&d.mode==3&&d.pos==9)d.start(d.targets[6]);});
        }).start();
    }
    void launch(String action){
        try{h.startActivity(new Intent(action));}
        catch(Exception e){status="Unavailable on this firmware";d.invalidate();}
    }
    void back(){
        if(busy)return;
        if(confirm){confirm=false;d.invalidate();return;}
        if(d.mode==9||d.mode==15||d.mode==16){d.panel(8);return;}
        if(d.mode==8&&d.last==4){d.panel(0);d.pos=4;return;}
        int pos=d.mode==10?0:d.mode==11?1:d.mode==8?2:d.mode==12?7:d.mode==13?11:8;
        d.panel(3);d.pos=pos;
    }
    void checkZoom(int rev){
        d.factoryZoom=0;
        if(h.getSharedPreferences("bridge",0).getString("key","").isEmpty())return;
        new Thread(()->{
            try{
                int z=new JSONObject(Bridge.query(h,"picture:zoom")).getInt("zoom");
                if(z>=80&&z<=100)d.post(()->{
                    if(revision==rev&&(d.mode==8||d.mode==16)){d.factoryZoom=z;d.invalidate();}
                });
            }catch(Exception ignored){ /* Local sizing still works without a helper. */ }
        }).start();
    }
    void choose(){
        if(busy)return;
        int p=d.pos;
        switch(d.mode){
            case 8:
                if(d.lab){
                    if(p==0)d.fit(d.savedFit==100?90:d.savedFit,false);
                    else if(p==1)d.panel(2);
                    else if(p==2)d.panel(7);
                    break;
                }
                if(p==0)d.panel(9);
                if(p==1)d.fit(d.initialFit(),false);
                if(p==2)d.panel(2);
                if(p==3)d.panel(7);
                if(p==4)d.panel(15);
                if(p==5)d.start(d.proj);
                break;
            case 9:
                if(p<4)change(1);
                else if(p==4)size=size==2?6:2;
                else if(p==5){
                    if(base==null){read();return;}
                    if(!changed()){status="Choose an edge first";break;}
                    if(confirm)apply();else confirm=true;
                }else back();
                break;
            case 15:
                if(p>=profiles.length)refresh();
                else if(!confirm)confirm=true;
                else submit("cal:restore:"+profiles[p]+";"+d.detail);
                break;
            case 10:
                if(p==1)launch(Settings.ACTION_WIFI_SETTINGS);
                else if(p==2)d.panel(5);
                else {refresh();d.pos=p;}
                break;
            case 11:
                if(p==0)launch(Settings.ACTION_BLUETOOTH_SETTINGS);else if(p==1)d.panel(4);else refresh();
                break;
            case 12:
                if(p==0)Keys.demo(h);
                if(p==1)launch(Settings.ACTION_INPUT_METHOD_SETTINGS);
                if(p==2)((android.view.inputmethod.InputMethodManager)h.getSystemService(Context.INPUT_METHOD_SERVICE)).showInputMethodPicker();
                if(p==3)h.handle(new Intent().putExtra("shortcut","test"));
                break;
            case 13:
                if(p==0)d.panel(0);
                else if(!confirm)confirm=true;else command("standby","Standby requested");
                break;
            case 14:
                if(p==0)d.panel(6);
                if(p==1)launch(Settings.ACTION_HOME_SETTINGS);
                if(p==2){if(d.lab)launch(Settings.ACTION_MANAGE_APPLICATIONS_SETTINGS);else if(!confirm)confirm=true;else command("recovery","");}
                if(p==3)launch(Settings.ACTION_SETTINGS);
                if(p==4)d.start(d.targets[5]);
                break;
        }
        d.invalidate();
    }
    void command(String cmd,String ok){
        confirm=false;busy=true;status="Contacting the Mac…";
        new Thread(()->{
            String result=Bridge.query(h,cmd);
            d.post(()->{busy=false;status=result==null?"Check the Mac helper":cmd.equals("recovery")?result:result.equals("1")?ok:"Unavailable";d.invalidate();});
        }).start();
    }
    boolean key(int k,KeyEvent e){
        if(k==4)return false;
        if(k==24||k==25||k==164)return false;
        if(busy)return true;
        if(d.mode==16){
            if(!d.trialFrame.isEmpty()&&k!=23&&k!=66&&k!=96)return true;
            if(k==82&&e.getRepeatCount()==0)h.pickMovie();
            if(k==19||k==20)d.rotatePicture(d.trialAngle+(k==19?5:-5),false);
            if(k==21||k==22)d.fit(d.trial+(k==22?1:-1),false);
            if((k==23||k==66||k==96)&&e.getRepeatCount()==0)d.fit(d.trial,true);
            return true;
        }
        if(k==23||k==66||k==96){if(e.getRepeatCount()==0)choose();return true;}
        if(k==82){if(!confirm)d.panel(3);return true;}
        if(k<19||k>22)return false;
        confirm=false;
        if(k==19||k==20)d.pos=(d.pos+items.length+(k==19?-1:1))%items.length;
        else if(d.mode==9&&d.pos<4)change(k==22?1:-1);
        else if(d.mode==9&&d.pos==4)size=k==22?6:2;
        else if(k==21)back();
        d.invalidate();return true;
    }
    void tap(int x,int y){
        if(d.mode==16){if(x<426||x>854)d.fit(d.trial+(x<426?-1:1),false);return;}
        int top=d.mode==9?146:142,dy=d.mode==9?61:d.mode==8?74:84;
        if(x<(d.mode==9?462:72)||x>(d.mode==9?818:544)||y<top||y>=top+items.length*dy)return;
        int index=(y-top)/dy;if(d.mode==15){index+=d.pos/5*5;if(index>=items.length)return;}if(d.pos!=index)confirm=false;
        d.pos=index;choose();
    }
    boolean changed(){for(int x:delta)if(x!=0)return true;return false;}
    void change(int sign){
        if(base==null){status="Start the Mac helper. Select Apply to retry.";return;}
        int[] a=pair[d.pos];
        int v=delta[a[0]]+sign*size;
        for(int i:a)if(Math.abs(v)>28||base[i]+v<0||base[i]+v>165){status="Adjustment limit for this edge";return;}
        delta[a[0]]=delta[a[1]]=v;
        status=changed()?"Preview only   ·   Choose Apply to save":"Current picture";
    }
    void read(){
        final int r=++revision;
        new Thread(()->{
            int[] loaded=new int[8];String angles="",msg="";
            try{
                String raw=Bridge.query(h,"cal:read");
                if(raw==null)throw new Exception();
                JSONObject j=new JSONObject(raw);
                if(j.optBoolean("moving")||j.optBoolean("busy"))msg="Wait for a stable picture. Select Apply to retry.";
                else{
                    for(int i=0;i<8;i++)loaded[i]=j.getJSONArray("values").getInt(i);
                    angles=j.getJSONArray("tilt").join(",")+(j.has("stamp")?":"+j.getString("stamp"):"");
                }
            }catch(Exception e){msg="Check the Mac helper. Select Apply to retry.";}
            final String t=angles,m=msg;
            d.post(()->{if(r!=revision||d.mode!=9)return;base=m.isEmpty()?loaded:null;tilt=t;status=m.isEmpty()?"Select the shape you see":m;d.invalidate();});
        }).start();
    }
    void loadProfiles(){
        int r=revision;
        new Thread(()->{
            ArrayList<String> names=new ArrayList<>(), ids=new ArrayList<>();
            String msg="Check the Mac helper. Choose Refresh to try again.";
            try{
                JSONObject db=new JSONObject(Bridge.query(h,"cal:read")).getJSONObject("profiles");
                for(Iterator<String> it=db.keys();it.hasNext();){
                    String id=it.next();
                    if(!id.matches("undo|baseline|original|[0-9a-f]{12}"))continue;
                    int index=id.equals("undo")?0:ids.size();
                    JSONObject profile=db.getJSONObject(id);
                    String seat=profile.optString("seat","");
                    ids.add(index,id);names.add(index,profile.getString("name")+(seat.isEmpty()?"":" · "+seat));
                }
                msg="Select a position and press OK twice to restore it. This moves all four corners. Save new positions from your phone.";
            }catch(Exception ignored){names.clear();ids.clear();}
            final String body=msg;
            d.post(()->{if(d.mode!=15||revision!=r)return;
                names.add("Refresh");items=names.toArray(new String[0]);profiles=ids.toArray(new String[0]);info=body;d.pos=0;d.invalidate();});
        }).start();
    }
    void apply(){
        confirm=false;busy=true;status="Sending changes…";
        StringBuilder a=new StringBuilder(),b=new StringBuilder();
        for(int i=0;i<8;i++){if(i>0){a.append(',');b.append(',');}a.append(base[i]);b.append(base[i]+delta[i]);}
        String cmd="cal:visual:"+a+":"+b+":"+tilt+";"+d.detail;
        submit(cmd);
    }
    void submit(String cmd){
        confirm=false;busy=true;status="Sending changes…";
        new Thread(()->{
            String outcome="Check the Mac helper and grid before retrying.";
            try{
                String reply=Bridge.query(h,cmd);
                if(reply!=null){
                    JSONObject res=new JSONObject(reply);
                    outcome=res.optString("error",res.optString("message",outcome));
                }
            }catch(Exception ignored){}
            final String result=outcome;
            d.post(()->{busy=false;status=result;base=null;Arrays.fill(delta,0);d.invalidate();});
        }).start();
    }
    void label(Canvas c,String s,int x,int y,int size,int color,int width){
        d.p.setTextSize(size);d.p.setTypeface(Typeface.DEFAULT_BOLD);
        d.text(c,android.text.TextUtils.ellipsize(s,new android.text.TextPaint(d.p),width,android.text.TextUtils.TruncateAt.END).toString(),x,y,size,color,true);
    }
    void draw(Canvas c){
        c.drawColor(ink);
        if(d.mode==9){preview(c);return;}
        d.text(c,"✦   A S T E R    O S      /      "+title,72,81,30,cyan,true);
        int page=d.mode==8?6:5,start=d.pos/page*page;
        for(int i=start;i<Math.min(items.length,start+page);i++){
            int y=142+(i-start)*(d.mode==8?74:84);boolean active=i==d.pos;
            d.box(c,72,y,472,d.mode==8?65:72,active?cyan:0xff202020);
            label(c,items[i],96,y+46,26,active?ink:white,405);
            d.text(c,"›",503,y+47,29,active?ink:dim,true);
        }
        d.box(c,586,142,622,408,0xff161616);
        String head=confirm?(d.mode==13?"Sleep now?":d.mode==15?"Restore position?":"Toggle recovery?"):headline;
        label(c,head,622,220,41,white,548);
        label(c,confirm?"OK to confirm   ·   Back to cancel":hint,622,267,24,cyan,550);
        String body=!d.lab&&d.mode==8&&d.pos==1?(d.factoryZoom>0?"Factory zoom "+d.factoryZoom+"%. SmartFit applies another scale inside Aster. Choose 100% in Aster to keep the factory size.":"Adjust Aster only. Check factory zoom before shrinking the picture twice."):confirm&&d.mode==15?items[d.pos]:confirm&&d.mode==14?"The Mac can return to Aster when the original launcher takes over. Choose Recovery again to turn this off.":info;
        d.p.setTypeface(Typeface.DEFAULT);d.p.setTextSize(24);
        String line="";int y=338;
        for(String word:body.split(" +")){
            if(d.p.measureText(line+word)>548){
                d.text(c,line,622,y,24,dim,false);line="";y+=36;
                if(y>510)break;
            }
            line+=word+" ";
        }
        if(y<=510)d.text(c,line,622,y,24,dim,false);
        label(c,status,72,608,24,cyan,1130);
        d.text(c,"↑ ↓   Move       OK   Select       Back   Return",72,670,22,dim,false);
    }
    void preview(Canvas c){
        int[] v=delta;
        float[] rect={0,0,1280,0,1280,720,0,720};
        float[] pts={v[0]*1.47f,v[1]*.99f,1280-v[2]*1.47f,v[3]*.99f,1280-v[4]*1.28f,720-v[5]*.81f,v[6]*1.28f,720-v[7]*.81f};
        Matrix m=new Matrix();m.setPolyToPoly(rect,0,pts,0,4);
        c.save();
        // Leave space to preview an outward change as well as inward trims.
        float zoom=1;
        for(int i=0;i<8;i++)zoom=Math.max(zoom,Math.abs(pts[i]/(i%2==0?640:360)-1));
        c.scale(1/zoom,1/zoom,640,360);c.concat(m);d.grid(c);c.restore();
        d.box(c,300,70,680,580,0xff161616);
        d.text(c,"F I N E - T U N E    /    BY EYE",465,119,23,cyan,true);
        for(int i=0;i<items.length;i++){
            int y=146+i*61;boolean on=d.pos==i;
            d.box(c,462,y,356,53,on?cyan:0xff292929);
            String text=i==5&&confirm?"OK again to apply":i==5&&base==null?(status.startsWith("Reading")?"Connecting…":"Retry connection"):items[i];
            d.text(c,text,481,y+35,23,on?ink:white,true);
            if(i<=4){int amount=i==4?size:v[pair[i][0]];
                d.text(c,(amount>0&&i<4?"+":"")+amount,748,y+35,23,on?ink:cyan,true);}
        }
        label(c,confirm?"The factory panel will briefly appear.":status,350,601,21,cyan,586);
        d.text(c,"←   Widen or lengthen       →   Shorten       Back   Cancel",350,632,19,dim,false);
    }
}

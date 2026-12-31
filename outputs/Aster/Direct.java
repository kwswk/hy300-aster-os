package local.aster.tv;
import java.io.*;
import java.net.*;
import java.util.*;
import java.security.SecureRandom;
import android.content.*;
import android.media.AudioManager;
import android.view.KeyEvent;

final class Direct extends Thread {
    volatile Home h;
    final String pin;
    volatile String address="Waiting for Wi-Fi";
    volatile boolean stopped;
    volatile ServerSocket server;
    long retry;
    final java.util.concurrent.ThreadPoolExecutor pool=new java.util.concurrent.ThreadPoolExecutor(1,3,10,java.util.concurrent.TimeUnit.SECONDS,new java.util.concurrent.SynchronousQueue<Runnable>());
    volatile long lastSeen;
    volatile android.graphics.Bitmap qr;
    volatile boolean bridge;
    final String token;
    boolean connected(){return lastSeen>0&&android.os.SystemClock.elapsedRealtime()-lastSeen<32000;}
    void makeCode(){
        try{
            com.google.zxing.common.BitMatrix m=new com.google.zxing.qrcode.QRCodeWriter().encode("http://"+address+"/",com.google.zxing.BarcodeFormat.QR_CODE,198,198);
            int n=m.getWidth();
            int[] px=new int[n*n];
            for(int y=0;y<n;y++)for(int x=0;x<n;x++)px[y*n+x]=m.get(x,y)?0xff071421:0xffffffff;
            qr=android.graphics.Bitmap.createBitmap(px,n,n,android.graphics.Bitmap.Config.ARGB_8888);
            h.deck.postInvalidate();
        }catch(Exception e){qr=null;}
    }
    Direct(Home home){
        h=home;
        SharedPreferences pref=h.getPreferences(0);
        pin=pref.getString("proPin",String.valueOf(10000000+new SecureRandom().nextInt(90000000)));
        token=pref.getString("proToken",UUID.randomUUID().toString());
        pref.edit().putString("proPin",pin).putString("proToken",token).apply();
    }
    void shutdown(){
        stopped=true;
        try{if(server!=null)server.close();}catch(IOException ignored){}
        pool.shutdownNow();interrupt();
    }
    InetAddress local() throws Exception {
        // Android emulator NAT hides guest Wi-Fi from the host. Use adb forward.
        if(h.deck.lab)return InetAddress.getByName("127.0.0.1");
        NetworkInterface net=NetworkInterface.getByName("wlan0");
        if(net!=null)for(InetAddress a:Collections.list(net.getInetAddresses()))
            if(a instanceof Inet4Address&&a.isSiteLocalAddress())return a;
        return null;
    }
    public void run(){
        while(!stopped)try{
            InetAddress ip=local();
            if(ip==null){qr=null;address="Waiting for Wi-Fi";h.deck.postInvalidate();Thread.sleep(4000);continue;}
            try(ServerSocket srv=new ServerSocket(8788,4,ip)){
                server=srv;srv.setSoTimeout(4000);
                address=ip.getHostAddress()+":8788";
                if(h.deck.lab)h.deck.postInvalidate();else makeCode();
                while(!stopped){
                    try{
                        final Socket s=srv.accept();
                        try{pool.execute(new Runnable(){public void run(){
                            try(Socket sock=s){
                                sock.setSoTimeout(1800);
                                if(!stopped&&(h.deck.lab?sock.getInetAddress().isLoopbackAddress():sock.getInetAddress().isSiteLocalAddress()))serve(sock);
                            }catch(IOException ignored){}
                        }});}catch(java.util.concurrent.RejectedExecutionException ex){s.close();}
                    }catch(SocketTimeoutException e){if(!ip.equals(local()))break;}
                    catch(IOException e){if(srv.isClosed())break;}
                }
            }
        }catch(Exception e){
            qr=null;address="Reconnecting";h.deck.postInvalidate();
            try{Thread.sleep(5000);}catch(Exception ignored){}
        }
    }
    void reply(Socket s,int code,byte[] bytes)throws IOException{
        OutputStream out=s.getOutputStream();
        out.write(("HTTP/1.1 "+code+" Response\r\nContent-Length: "+bytes.length+"\r\nConnection: close\r\nContent-Type: text/html; charset=utf-8\r\nX-Frame-Options: DENY\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n\r\n").getBytes());
        out.write(bytes);out.flush();
    }
    void serve(Socket s)throws IOException{
        BufferedInputStream in=new BufferedInputStream(s.getInputStream());
        StringBuilder head=new StringBuilder();
        long until=android.os.SystemClock.elapsedRealtime()+2200;
        while(head.length()<8192){
            int v=in.read();if(v<0||android.os.SystemClock.elapsedRealtime()>until)return;
            head.append((char)v);
            if(v==10&&head.length()>=4&&head.substring(head.length()-4).equals("\r\n\r\n"))break;
        }
        String[] lines=head.toString().split("\r\n");
        Map<String,String> fields=new HashMap<>();
        for(String l:lines){int i=l.indexOf(':');if(i>0)fields.put(l.substring(0,i).toLowerCase(Locale.US),l.substring(i+1).trim());}
        if(!address.equals(fields.get("host")))return;
        if(lines[0].startsWith("GET / HTTP/")){
            try(InputStream html=h.getAssets().open("direct.html")){
                ByteArrayOutputStream data=new ByteArrayOutputStream();
                byte[] b=new byte[2048];int n;
                while((n=html.read(b))>0)data.write(b,0,n);
                reply(s,200,data.toByteArray());
            }return;
        }
        byte[] empty=new byte[0];
        if(!lines[0].startsWith("POST /key HTTP/")||!("http://"+address).equals(fields.get("origin")))return;
        long now=android.os.SystemClock.elapsedRealtime();
        boolean paired=token.equals(fields.get("x-remote"));
        synchronized(this){if(stopped)return;if(!paired&&(now<retry||!pin.equals(fields.get("x-remote")))){
            if(now>=retry)retry=now+1500;
            reply(s,403,empty);return;
        }}
        String len=fields.get("content-length");
        if(len==null||!len.matches("[1-9][0-9]{0,2}")||Integer.parseInt(len)>420)return;
        StringBuilder b=new StringBuilder();
        for(int i=0;i<Integer.parseInt(len);i++)b.append((char)in.read());
        final String key=b.toString();
        if(key.equals("pair")&&!paired){reply(s,200,token.getBytes("US-ASCII"));return;}
        if(!paired){reply(s,403,empty);return;}
        if(h.deck.lab){
            // The emulator has no Mac bridge. Only expose native capabilities.
            if(key.startsWith("fast:")){reply(s,400,empty);return;}
            if(key.matches("(picture|cal|pad|live|text):.*|erase|enter|space|test")){reply(s,400,empty);return;}
            if(!h.front&&!key.matches("home|minus|plus|play|leave|status|favorites:.*")){
                reply(s,412,empty);return;
            }
        }
        if(key.startsWith("picture:")||key.startsWith("pad:")||key.startsWith("live:")||key.startsWith("fast:")){
            boolean reconnect=!connected();lastSeen=now;
            if(reconnect)h.deck.postInvalidate();
        }
        if(key.equals("poweroff")){
            if(h.deck.lab){reply(s,400,empty);return;}
            reply(s,Bridge.press(h,"poweroff")?204:409,empty);return;
        }
        if(key.matches("picture:(read|zoom|set:[1-6]:[0-9]{1,3}:[0-9]{1,3})")){
            String info=Bridge.query(h,key);
            if(info==null)reply(s,503,empty);else reply(s,200,info.getBytes("UTF-8"));
            return;
        }
        if(key.matches("pad:(click|-?[0-9]{1,3},-?[0-9]{1,3},-?[0-9])|live:[0-9A-Za-z+/=]{1,24}|fast:(off|erase|enter|space)")){
            reply(s,Bridge.press(h,key)?204:409,empty);return;
        }
        if(key.matches("fast:(up|down|left|right|ok|menu|back|home|play|minus|plus)")){
            String local=key.substring(5);
            if(!h.front&&!local.matches("minus|plus|play")){
                if(Bridge.press(h,key)){reply(s,204,empty);return;}
                if(!local.equals("home")){reply(s,409,empty);return;}
            }
            h.runOnUiThread(()->{if(!stopped)action(local);});
            reply(s,204,empty);return;
        }
        if(key.startsWith("cal:")&&key.matches("cal:[0-9A-Za-z:.,_-]{1,412}")){
            lastSeen=android.os.SystemClock.elapsedRealtime();
            if(key.startsWith("cal:plan:")||key.startsWith("cal:system:")||key.startsWith("cal:save:")||key.startsWith("cal:apply:")||key.startsWith("cal:restore:"))
                {String info=Bridge.query(h,key+";"+h.getPreferences(0).getString("detail",""));
                 if(info==null)reply(s,503,empty);else reply(s,200,info.getBytes("UTF-8"));return;}
            String info=Bridge.query(h,key);
            if(info==null)reply(s,503,empty);else reply(s,200,info.getBytes("UTF-8"));return;
        }
        if(key.matches("detail:([0-9]{144})?")){
            h.runOnUiThread(new Runnable(){public void run(){if(!stopped)h.deck.profile(key.substring(7));}});
            reply(s,204,empty);return;
        }
        if(key.equals("frame:home")){
            reply(s,200,h.deck.homeCorners().getBytes("US-ASCII"));return;
        }
        if(key.equals("frame:read")){
            reply(s,200,h.getPreferences(0).getString("seatModel","").getBytes("US-ASCII"));return;
        }
        if(key.equals("frame:save")){
            if(!h.front||h.deck.mode!=16||h.deck.trialFrame.isEmpty()){reply(s,409,empty);return;}
            h.runOnUiThread(()->{
                if(!stopped&&h.front&&h.deck.mode==16&&!h.deck.trialFrame.isEmpty())h.deck.fit(h.deck.trial,true);
            });
            reply(s,204,empty);
            return;
        }
        if(key.startsWith("frame:preview:")){
            String[] fieldsFrame=key.substring(14).split(":",2);
            String coords=fieldsFrame[0],model=fieldsFrame.length==2?fieldsFrame[1]:"";
            if(!h.front||h.movieOpen()||h.deck.frameMatrix(coords)==null){reply(s,409,empty);return;}
            h.runOnUiThread(()->{if(!stopped&&h.front&&!h.movieOpen())h.deck.previewFrame(coords,model);});
            reply(s,204,empty);
            return;
        }
        if(key.equals("rotate:read")){
            reply(s,200,Integer.toString(h.getPreferences(0).getInt("pictureAngle",0)).getBytes("US-ASCII"));
            return;
        }
        if(key.matches("rotate:(preview|save):-?[0-9]{1,3}")){
            int angle=Integer.parseInt(key.substring(key.lastIndexOf(':')+1));
            if(Math.abs(angle)>250||!h.front||h.movieOpen()){reply(s,409,empty);return;}
            h.runOnUiThread(()->{
                if(!stopped&&h.front&&!h.movieOpen())h.deck.rotatePicture(angle,key.startsWith("rotate:save:"));
            });
            reply(s,204,empty);
            return;
        }
        if(key.equals("fit:read")){
            reply(s,200,Integer.toString(h.getPreferences(0).getInt("smartFit",100)).getBytes("US-ASCII"));return;
        }
        if(key.matches("fit:(preview|save):(8[5-9]|9[0-9]|100)|fit:zoom|fit:movie:(8[5-9]|9[0-9]|100)")){
            if(!h.front){reply(s,409,empty);return;}
            h.runOnUiThread(()->{
                if(!h.front||stopped)return;
                if(key.startsWith("fit:preview:")&&h.movieOpen()){h.resizeMovie(Integer.parseInt(key.substring(12)));return;}
                h.closeMovie();
                if(key.startsWith("fit:movie:")){h.deck.fit(Integer.parseInt(key.substring(10)),false);h.pickMovie();}
                else if(key.equals("fit:zoom")){h.deck.panel(8);h.deck.start(h.deck.proj);}
                else h.deck.fit(Integer.parseInt(key.substring(key.lastIndexOf(':')+1)),key.startsWith("fit:save:"));
            });
            reply(s,204,empty);return;
        }
        if(key.matches("favorites:[0-9a-f-]{0,36}")){
            Home.Deck deck=h.deck;
            String version=deck.favoriteVersion;
            if(key.substring(10).equals(version))reply(s,204,empty);
            else reply(s,200,("[\""+version+"\","+deck.favoriteJson+"]").getBytes("UTF-8"));
            return;
        }
        if(key.equals("slots")){
            org.json.JSONArray a=new org.json.JSONArray();
            for(int i=0;i<4;i++)a.put(h.deck.caption[i]);
            reply(s,200,a.toString().getBytes("UTF-8"));return;
        }
        if(key.matches("text:[A-Za-z0-9+/=]{1,176}|erase|enter|space")){
            reply(s,Bridge.press(h,key)?204:409,empty);return;
        }
        if(!key.matches("chart|fav[0-4]|edit[0-4]|test|status|up|down|left|right|ok|menu|back|home|grid|project|airplay|minus|plus|play|audio|quick|hdmi|leave")){reply(s,400,empty);return;}
        if(key.equals("leave")){lastSeen=0;h.deck.postInvalidate();reply(s,204,empty);return;}
        boolean first=!connected();lastSeen=now;
        if(first)h.deck.postInvalidate();
        if(key.equals("status")){
            if(h.deck.lab){reply(s,200,(h.front?"Aster Lab":"Lab background").getBytes("UTF-8"));return;}
            bridge=Bridge.press(h,"status");
            reply(s,200,(bridge?"Full remote":h.front?"Aster controls":"Mac offline").getBytes("UTF-8"));return;
        }
        if(!h.deck.lab&&!h.front&&!key.matches("minus|plus|play")){
            bridge=Bridge.press(h,key);
            if(bridge){reply(s,204,empty);return;}
            if(!key.equals("home")){reply(s,409,empty);return;}
        }
        h.runOnUiThread(new Runnable(){public void run(){if(!stopped)action(key);}});
        reply(s,204,empty);
    }
    void action(String k){
        AudioManager a=(AudioManager)h.getSystemService("audio");
        if(k.equals("status"))return;
        if(k.equals("plus")||k.equals("minus")){if(h.front)h.onKeyDown(k.equals("plus")?24:25,null);else a.adjustStreamVolume(3,k.equals("plus")?1:-1,1);return;}
        if(k.equals("play")){for(int i=0;i<2;i++)a.dispatchMediaKeyEvent(new KeyEvent(i,85));return;}
        if(h.typing!=null&&h.typing.isShowing()){
            h.typing.dismiss();
            if(k.equals("back")||k.equals("ok"))return;
        }
        if(k.equals("home")){h.closeMovie();
            if(h.front)h.deck.panel(0);
            else h.startActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).setClass(h,Home.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));return;
        }
        if(!h.front)return;
        if(!k.matches("up|down|left|right|back|ok|menu"))h.closeMovie();
        if(k.matches("fav[0-4]|edit[0-4]|test")){h.handle(new Intent().putExtra("shortcut",k));return;}
        if(k.equals("quick")||k.equals("audio")){h.deck.panel(k.equals("quick")?3:4);return;}
        if(k.equals("hdmi")){h.deck.start(h.deck.targets[0]);return;}
        if(k.equals("chart")){h.deck.panel(7);return;}
        if(k.equals("grid")){h.deck.mode=2;h.deck.invalidate();return;}
        if(k.equals("project")){h.deck.panel(8);return;}
        if(k.equals("airplay")){h.deck.start(h.deck.targets[1]);return;}
        int i=Arrays.asList("up","down","left","right","ok","menu","back").indexOf(k);
        if(i<0)return;
        int code=new int[]{19,20,21,22,23,82,4}[i];
        for(int action=0;action<2;action++)h.dispatchKeyEvent(new KeyEvent(action,code));
    }
}

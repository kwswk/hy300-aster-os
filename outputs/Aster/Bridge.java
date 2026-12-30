package local.aster.tv;
import android.content.*;
import java.io.*;
import java.net.*;
public final class Bridge extends BroadcastReceiver {
    public void onReceive(Context c,Intent i){
        String key=i.getStringExtra("key");
        if(key!=null&&key.matches("[a-f0-9]{64}"))c.getSharedPreferences("bridge",0).edit().putString("key",key).apply();
    }
    static String query(Context c,String cmd){
        String auth=c.getSharedPreferences("bridge",0).getString("key","");
        if(auth.isEmpty())return null;
        try(Socket sock=new Socket()){
            sock.connect(new InetSocketAddress("127.0.0.1",8790),550);
            sock.setSoTimeout(cmd.startsWith("picture:")?12000:5400);
            sock.getOutputStream().write((auth+" "+cmd+"\n").getBytes("US-ASCII"));
            return new BufferedReader(new InputStreamReader(sock.getInputStream(),"UTF-8")).readLine();
        }catch(IOException e){return null;}
    }
    static boolean press(Context c,String key){
        String auth=c.getSharedPreferences("bridge",0).getString("key","");
        if(auth.isEmpty())return false;
        try(Socket sock=new Socket()){
            sock.connect(new InetSocketAddress("127.0.0.1",8790),450);
            sock.setSoTimeout(5000);
            sock.getOutputStream().write((auth+" "+key+"\n").getBytes("US-ASCII"));
            return sock.getInputStream().read()==49;
        }catch(IOException e){return false;}
    }
}

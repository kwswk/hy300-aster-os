package local.aster.tv;
import org.junit.*;import static org.junit.Assert.*;
import org.junit.runner.RunWith;
import org.robolectric.*;import org.robolectric.annotation.*;
import android.graphics.*;import android.view.*;import android.content.*;
@RunWith(RobolectricTestRunner.class)
@Config(manifest=Config.NONE,sdk=30,qualifiers="land-xhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public class RowTest{
 Home h;
 @Before public void init(){
   RuntimeEnvironment.getApplication().getSharedPreferences("Home",0).edit().putBoolean("remote",false).commit();
   org.robolectric.android.controller.ActivityController<Home> ac=Robolectric.buildActivity(Home.class);h=ac.get();
   h.getPreferences(0).edit().putBoolean("remote",false).commit();
   ac.setup();h.deck.layout(0,0,1280,720);
 }
 static void snap(View view,String file)throws Exception{
   Bitmap b=Bitmap.createBitmap(1280,720,Bitmap.Config.ARGB_8888);
   view.draw(new Canvas(b));
   try(java.io.FileOutputStream f=new java.io.FileOutputStream("work/"+file+".png")){b.compress(Bitmap.CompressFormat.PNG,100,f);}
 }
 @Test public void film()throws Exception{
  h.deck.fit(90,false);h.onActivityResult(701,android.app.Activity.RESULT_CANCELED,null);assertFalse(h.movieOpen());
  h.onActivityResult(701,android.app.Activity.RESULT_OK,new Intent().setData(android.net.Uri.parse("content://media/video/1")));
  assertTrue(h.movieOpen());
  android.widget.VideoView v=org.robolectric.util.ReflectionHelpers.getField(h,"movie");
  View group=(View)v.getParent();group.layout(0,0,1280,720);h.resizeMovie(90);
  assertEquals(1152,v.getLayoutParams().width);assertEquals(648,v.getLayoutParams().height);
  h.dispatchKeyEvent(new KeyEvent(0,20));assertEquals(1280*89/100,v.getLayoutParams().width);
  h.dispatchKeyEvent(new KeyEvent(0,4));assertFalse(h.movieOpen());assertEquals(100,h.deck.savedFit);
 }
 String pins(Direct d,String key,String auth)throws Exception{
  String req="POST /key HTTP/1.1\r\nHost: "+d.address+"\r\nOrigin: http://"+d.address+"\r\nX-Remote: "+auth+"\r\nContent-Length: "+key.length()+"\r\n\r\n"+key;
  java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();
  d.serve(new java.net.Socket(){
   public java.io.InputStream getInputStream(){return new java.io.ByteArrayInputStream(req.getBytes());}
   public java.io.OutputStream getOutputStream(){return out;}
  });
  return out.toString("UTF-8");
 }
 @Test public void sync()throws Exception{
  Direct d=new Direct(h);d.address="192.0.2.1:8788";
  String data=pins(d,"favorites:",d.token);
  assertTrue(data.startsWith("HTTP/1.1 200"));
  org.json.JSONArray payload=new org.json.JSONArray(data.split("\r\n\r\n")[1]);
  assertEquals(5,payload.getJSONArray(1).length());
  String key="favorites:"+payload.getString(0);
  h.deck.loadFav();assertTrue(pins(d,key,d.token).startsWith("HTTP/1.1 204"));
  h.deck.caption[4]="Media";h.deck.publishFavorites();assertTrue(pins(d,key,d.token).contains("Media"));
  assertTrue(pins(d,"favorites:","none").startsWith("HTTP/1.1 403"));
  d.shutdown();
 }
 @Test public void favorites()throws Exception{
    Home.Deck d=h.deck;d.panel(0);assertEquals(8,d.pos);
    for(int i=0;i<5;i++){d.pos=8+i;d.moveHome(20);assertTrue(d.pos>=0&&d.pos<4);d.moveHome(19);assertEquals(8+i,d.pos);}
    d.select();assertEquals(4,d.editing);
    d.apps.clear();d.apps.add("com.example/.Demo");d.pos=0;d.assign();assertEquals("com.example",d.fav[4]);
    d.edit(0);d.apps.clear();d.apps.add("com.example/.Demo");d.pos=0;d.assign();assertEquals("com.example",d.fav[0]);assertEquals(d.yt,d.fav[4]);
    d.edit(4);assertEquals("clear",d.apps.get(0));d.select();assertEquals("",d.fav[4]);
    assertEquals(12,d.pos);d.moveHome(22);assertEquals(12,d.pos);
    d.onKeyDown(82,new KeyEvent(0,82));assertEquals(4,d.editing);
 }
 @Test public void blackBackground(){
  Home.Deck d=h.deck;d.savedFit=100;
  Bitmap b=Bitmap.createBitmap(1280,720,Bitmap.Config.ARGB_8888);
  for(int mode:new int[]{0,3,8}){
   d.panel(mode);d.draw(new Canvas(b));
   assertEquals(Color.BLACK,b.getPixel(12,12));
   assertEquals(Color.BLACK,b.getPixel(1250,166));
  }
 }
 @Test public void scaledDetail(){
  Home.Deck d=h.deck;d.savedFit=85;d.panel(0);
  assertEquals(1,d.detailCell(0,0));assertEquals(142,d.detailCell(1279,719));
  d.panel(7);assertEquals(0,d.detailCell(0,0));assertEquals(143,d.detailCell(1279,719));
 }
 @Test public void combinedSize()throws Exception{
  Home.Deck d=h.deck;d.savedFit=100;
  d.factoryZoom=90;assertEquals(100,d.initialFit());
  d.factoryZoom=95;assertEquals(95,d.initialFit());
  d.factoryZoom=80;assertEquals(100,d.initialFit());
  d.factoryZoom=100;assertEquals(90,d.initialFit());
  d.factoryZoom=90;d.fit(d.initialFit(),false);snap(d,"combined-size");
  assertTrue(pins(new Direct(h),"fit:read",h.getPreferences(0).getString("proToken","")).endsWith("100"));
 }
 @Test public void sizing()throws Exception{
  Home.Deck d=h.deck;d.panel(8);d.pos=1;d.select();assertEquals(16,d.mode);assertEquals(90,d.trial);
  for(int n:new int[]{85,90,95,100}){
    d.fit(n,false);assertEquals(100,d.savedFit);
    snap(d,"size"+n);
    Bitmap b=Bitmap.createBitmap(1280,720,Bitmap.Config.ARGB_8888);
    d.draw(new Canvas(b));int x=1280*(100-n)/200;
    if(x>0){assertEquals(Color.BLACK,b.getPixel(x-1,220));assertEquals(Color.BLACK,b.getPixel(1280-x,220));}
    assertNotEquals(Color.BLACK,b.getPixel(x+3,220));assertNotEquals(Color.BLACK,b.getPixel(1276-x,220));
  }
  d.fit(85,false);h.shell.back();assertEquals(100,d.savedFit);
  d.fit(90,true);assertEquals(90,h.getPreferences(0).getInt("smartFit",100));snap(d,"fit-home");
  for(int mode:new int[]{2,7,9}){d.panel(mode);assertEquals(1f,d.fitScale(),0f);}
  d.fit(100,true);assertEquals(1f,d.fitScale(),0f);
 }
 @Test public void panels()throws Exception{
    for(int i:new int[]{0,3,4,6,7,8,9,10,11,12,13,14,15}){h.deck.panel(i);snap(h.deck,"os-"+i);}
    h.deck.panel(0);h.deck.pos=4;h.deck.select();assertEquals(8,h.deck.mode);
    h.deck.select();assertEquals(9,h.deck.mode);
    Shell s=h.shell;s.base=new int[]{30,114,85,165,3,152,9,57};s.change(1);snap(h.deck,"os-preview");
    assertArrayEquals(new int[]{2,0,2,0,0,0,0,0},s.delta);
    h.deck.pos=3;s.change(1);assertEquals(0,s.delta[3]);
    h.deck.pos=5;s.choose();assertTrue(s.confirm);s.back();assertFalse(s.confirm);
    s.back();assertEquals(8,h.deck.mode);s.back();assertEquals(0,h.deck.mode);
 }
 @Test public void keyboard()throws Exception{
    StringBuilder out=new StringBuilder();
    Keys.Board board=new Keys.Board(h,s->out.append(s));board.reset();
    board.demo=true;board.layout(0,0,1280,720);snap(board,"os-keys");
    board.press();assertEquals("q",out.toString());
    for(int i=0;i<2;i++){board.punct=i==1;for(int r=0;r<4;r++)for(int j=0;j<10;j++)assertEquals(1,board.key(r,j).length());}
 }

 @Test public void offlineMedia() throws Exception {
  Direct d=new Direct(h);h.front=false;d.address="aster.test";
  for(String k:new String[]{"fast:plus","fast:minus","fast:play"}){
   d.lastSeen=0;
   String req="POST /key HTTP/1.1\r\nHost: aster.test\r\nOrigin: http://aster.test\r\nX-Remote: "+d.token+"\r\nContent-Length: "+k.length()+"\r\n\r\n"+k;
   java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();
   d.serve(new java.net.Socket(){
    public java.io.InputStream getInputStream(){return new java.io.ByteArrayInputStream(req.getBytes());}
    public java.io.OutputStream getOutputStream(){return out;}
   });
   assertTrue(out.toString(),out.toString().contains("204"));assertTrue(d.connected());
  }
 }

 @Test public void emulatorProduct() throws Exception {
   Home.Deck d=h.new Deck(true);h.deck=d;h.shell=new Shell(h);
   d.layout(0,0,1280,720);d.loadFav();d.panel(0);
   assertEquals("Movies",d.names[0]);
   for(String id:d.fav)assertEquals("",id);
   snap(d,"aster-lab-home");
   Direct remote=new Direct(h);
   assertEquals("127.0.0.1",remote.local().getHostAddress());
   remote.address="127.0.0.1:8788";
   h.front=false;
   assertTrue(pins(remote,"status",remote.token).endsWith("Lab background"));
   assertTrue(pins(remote,"up",remote.token).contains("412 Response"));
   assertTrue(pins(remote,"home",remote.token).contains("204 Response"));
   assertEquals(Home.class.getName(),Shadows.shadowOf(h).getNextStartedActivity().getComponent().getClassName());
   assertTrue(pins(remote,"plus",remote.token).contains("204 Response"));
   h.front=true;
   assertTrue(pins(remote,"status",remote.token).endsWith("Aster Lab"));
   assertTrue(pins(remote,"up","wrong").contains("403 Response"));
   d.select();assertEquals(0,d.editing);assertFalse(d.apps.contains("yt"));
   d.panel(8);assertEquals(3,h.shell.items.length);d.select();assertEquals(16,d.mode);
   d.panel(8);d.pos=1;d.select();assertEquals(2,d.mode);d.select();assertEquals(8,d.mode);
   d.panel(14);assertEquals("Manage apps",h.shell.items[2]);snap(d,"aster-lab-system");
   d.panel(3);d.pos=9;d.select();
   assertEquals(android.provider.Settings.ACTION_HOME_SETTINGS,Shadows.shadowOf(h).getNextStartedActivity().getAction());
 }
}

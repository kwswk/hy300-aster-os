package local.aster.tv;
public class PictureTest {
 public int value=50;
 public int getPQValue(int i){return value;}
 public void setPQValue(int i,int v){if(v!=70)value=v;}
 public static void main(String[] args)throws Exception {
 PictureTest t=new PictureTest();
 if(Picture.run(PictureTest.class,t,new String[]{"5","50","42"})[4]!=42)throw new Error();
 for(String s:new String[]{"5 50 37","6 42 19","1 42 101","1 42 70"}){
 try{Picture.run(PictureTest.class,t,s.split(" "));throw new Error();}
 catch(IllegalArgumentException|IllegalStateException expected){}
 }
 System.out.println("Picture checks passed");}
}

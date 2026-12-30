package local.aster.tv;
import java.lang.reflect.Method;
import java.util.Arrays;

/** One request via the paired Mac, using only the projector's installed TV service. */
public final class Picture {
    static int[] levels(Object tv,Method get) throws Exception {
        int[] a=new int[6];
        for(int i=0;i<6;i++){
            a[i]=((Number)get.invoke(tv,i+1)).intValue();
            if(a[i]<0||a[i]>100)throw new IllegalStateException("range");
        }
        return a;
    }
    static int[] run(Class<?> api,Object tv,String[] args)throws Exception {
        Method get=api.getMethod("getPQValue",int.class);
        int[] old=levels(tv,get);
        if(args.length==0)return old;
        if(args.length!=3)throw new IllegalArgumentException();
        int channel=Integer.parseInt(args[0]),from=Integer.parseInt(args[1]),to=Integer.parseInt(args[2]);
        if(channel<1||channel>6||old[channel-1]!=from||to<(channel==6?20:0)||to>100)throw new IllegalArgumentException();
        Method set=api.getMethod("setPQValue",int.class,int.class);
        set.invoke(tv,channel,to);
        int[] now=levels(tv,get);
        if(now[channel-1]!=to)throw new IllegalStateException("readback");
        return now;
    }
    public static void main(String[] args){
        try{
            Class<?> api=Class.forName("vendor.aw.homlet.tvsystem.tvserver.V1_0.ITvServer");
            Object tv=api.getMethod("getService",boolean.class).invoke(null,false);
            if(tv==null)throw new IllegalStateException();
            System.out.println("ASTER_PQ "+Arrays.toString(run(api,tv,args)));
        }catch(Exception|LinkageError e){System.out.println("ASTER_UNAVAILABLE");}
    }
}

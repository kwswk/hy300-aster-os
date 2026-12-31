package local.aster.tv;
import android.content.Context;
import android.graphics.*;
import android.inputmethodservice.InputMethodService;
import android.view.*;
import android.view.inputmethod.*;

/** Stateless D-pad input. No surrounding text requests, suggestions, logging or network. */
public final class Keys extends InputMethodService {
    Board board;
    interface Sink {void send(String s);}
    @Override public View onCreateInputView(){return board=new Board(this,this::send);}
    @Override public boolean onEvaluateFullscreenMode(){return false;}
    @Override public void onStartInputView(EditorInfo e,boolean restarting){
        super.onStartInputView(e,restarting);if(board!=null)board.reset();
    }
    void send(String s){
        InputConnection c=getCurrentInputConnection();if(c==null)return;
        if(s.equals("Close"))requestHideSelf(0);
        else if(s.equals("Delete"))sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL);
        else if(s.equals("Enter")){if(!sendDefaultEditorAction(true))sendDownUpKeyEvents(66);}
        else c.commitText(s.equals("Space")?" ":s,1);
    }
    public boolean onKeyDown(int k,KeyEvent e){
        if(isInputViewShown()&&board!=null&&board.move(k,e))return true;
        return super.onKeyDown(k,e);
    }
    public boolean onKeyUp(int k,KeyEvent e){
        if(isInputViewShown()&&Board.handles(k))return true;
        return super.onKeyUp(k,e);
    }
    static void demo(Home h){
        android.app.Dialog dialog=new android.app.Dialog(h,android.R.style.Theme_Material_NoActionBar_Fullscreen);
        Board b=new Board(h,null);
        b.sink=s->{
            if(s.equals("Close")||s.equals("Enter"))dialog.dismiss();
            else if(s.equals("Delete"))b.sample=b.sample.substring(0,Math.max(0,b.sample.length()-1));
            else if(b.sample.length()<42)b.sample+=s.equals("Space")?" ":s;
            b.invalidate();
        };
        b.demo=true;dialog.setContentView(b);dialog.show();b.requestFocus();
    }
    static final class Board extends View {
        final Paint p=new Paint(3);
        int row,col;boolean upper,punct,demo;String sample="";
        Sink sink;
        final String[] normal={"1234567890","qwertyuiop","asdfghjkl'","zxcvbnm@.-"};
        final String[] symbols={"!@#$%^&*()","_+-=[]{}<>","/?:;,.~|"+(char)92+(char)34,"0123456789"};
        final String[] actions={"Shift","#+=","Space","Delete","Enter","Close"};
        Board(Context c,Sink output){super(c);sink=output;setFocusableInTouchMode(true);}
        void reset(){row=1;col=0;upper=punct=false;invalidate();}
        protected void onMeasure(int w,int h){
            int width=MeasureSpec.getSize(w);setMeasuredDimension(width,demo?MeasureSpec.getSize(h):Math.min(width*335/1280,getResources().getDisplayMetrics().heightPixels/2));
        }
        String key(int r,int i){
            if(r==4)return i==1&&punct?"ABC":actions[i];
            String s=(punct?symbols:normal)[r].substring(i,i+1);return upper?s.toUpperCase(java.util.Locale.ROOT):s;
        }
        void press(){
            if(row==4&&col==0)upper=!upper;
            else if(row==4&&col==1)punct=!punct;
            else sink.send(key(row,col));
            invalidate();
        }
        static boolean handles(int k){return k>=19&&k<=23||k==66||k==96;}
        boolean move(int k,KeyEvent e){
            if(!handles(k))return false;
            if(k==23||k==66||k==96){if(e.getRepeatCount()==0||row==4&&col==3)press();return true;}
            int n=row==4?6:10;
            if(k==21||k==22)col=(col+n+(k==21?-1:1))%n;
            else{row=(row+5+(k==19?-1:1))%5;col=(int)((col+.5)*(row==4?6:10)/n);}
            invalidate();return true;
        }
        public boolean onKeyDown(int k,KeyEvent e){return move(k,e)||super.onKeyDown(k,e);}
        public boolean onTouchEvent(MotionEvent e){
            if(e.getAction()==MotionEvent.ACTION_UP){
                float y=e.getY()* (demo?720:335)/getHeight()-(demo?395:10);
                int r=(int)(y/63);float x=e.getX()*1280/getWidth()-40;
                if(y>=0&&r<5&&x>=0&&x<1200){row=r;col=(int)(x/(row==4?200:120));press();}
            }
            return true;
        }
        public void onDraw(Canvas c){
            c.drawColor(0xff000000);c.scale(getWidth()/1280f,getHeight()/(demo?720f:335f));
            p.setTextAlign(Paint.Align.CENTER);p.setTypeface(Typeface.DEFAULT_BOLD);
            if(demo){
                p.setTextSize(26);p.setColor(0xff8df4dc);c.drawText("ASTER KEYBOARD    /    PREVIEW",640,105,p);
                p.setColor(Color.WHITE);p.setTextSize(34);c.drawText(sample.isEmpty()?"Try typing with the D-pad":sample.substring(Math.max(0,sample.length()-28)),640,221,p);
                p.setTextSize(23);c.drawText("This preview clears when you close it.",640,308,p);c.translate(0,385);
            }
            for(int r=0;r<5;r++)for(int i=0;i<(r==4?6:10);i++){
                int w=r==4?200:120,x=40+w*i,y=10+63*r;
                boolean on=row==r&&col==i;
                p.setColor(on?0xff8df4dc:r==4&&i==0&&upper?0xff306c70:0xff292929);
                c.drawRoundRect(x+4,y+3,x+w-4,y+60,12,12,p);
                p.setColor(on?0xff000000:Color.WHITE);p.setTextSize(r==4?23:28);
                c.drawText(key(r,i),x+w/2,y+40,p);
            }
        }
    }
}

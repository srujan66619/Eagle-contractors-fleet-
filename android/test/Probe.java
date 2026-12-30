package in.eaglecontractors.shift;

import android.app.*;
import android.content.*;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.ByteArrayInputStream;
import java.util.function.BooleanSupplier;

/** Built only in the temporary instrumentation APK. No credentials or live office. */
public final class Probe extends Instrumentation {
    public void onCreate(Bundle b){super.onCreate(b);start();}
    private MainActivity screen;
    private WebView web;
    private volatile boolean open=true;
    private final java.util.concurrent.CountDownLatch slowPage=new java.util.concurrent.CountDownLatch(1);
    private volatile String failure;
    private void ui(Runnable action){
        runOnMainSync(()->{
            try{action.run();}catch(Throwable t){failure=t.toString();}
        });
        if(failure!=null)throw new AssertionError(failure);
    }
    private void waitFor(String label,BooleanSupplier test){
        for(int i=0;i<100;i++){
            if(test.getAsBoolean()){System.out.println(label);return;}
            SystemClock.sleep(150);
        }
        throw new AssertionError(label);
    }
    private View find(View v,Class<?> kind,String label){
        if(kind.isInstance(v)&&(label==null||label.contentEquals(((TextView)v).getText())))return v;
        if(v instanceof ViewGroup){
            ViewGroup group=(ViewGroup)v;
            for(int i=0;i<group.getChildCount();i++){
                View hit=find(group.getChildAt(i),kind,label);
                if(hit!=null)return hit;
            }
        }
        return null;
    }
    private View find(Class<?> kind,String label){return find(screen.getWindow().getDecorView(),kind,label);}
    private static final String BASE="https://127.0.0.1",PAGE=BASE+"/mobileattendance/";
    private static final String ACCOUNT=BASE+":1-2";
    private SharedPreferences prefs;
    public void onStart(){
        Bundle result=new Bundle();
        try{
            screen=(MainActivity)startActivitySync(new Intent(getTargetContext(),MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            prefs=screen.getSharedPreferences("duty",0);
            ui(()->{
                EditText field=(EditText)find(EditText.class,null);
                Button connect=(Button)find(Button.class,"Connect");
                for(String bad:new String[]{"http://example.org","https://u@example.org","https://example.org/path"}){
                    field.setText(bad);connect.performClick();
                    if(field.getError()==null)throw new AssertionError("accepted "+bad);
                }
                field.setText(BASE);connect.performClick();
                web=(WebView)find(WebView.class,null);
                if(web.getSettings().getAllowFileAccess()||web.getSettings().getAllowContentAccess())
                    throw new AssertionError("unsafe WebView settings");
            });
            waitFor("offline recovery visible",()->{
                boolean[] visible={false};
                ui(()->visible[0]=find(Button.class,"Try again").isShown()&&find(Button.class,"Change server").isShown());
                return visible[0];
            });
            ui(()->{
                if(find(ProgressBar.class,null).isShown())throw new AssertionError("progress after error");
                screen.getPreferences(0).edit().putString("theme","Indigo").apply();
                CookieManager.getInstance().setCookie(BASE,"sessionid=test; Secure");
                WebViewClient client=web.getWebViewClient();
                web.setWebViewClient(new WebViewClient(){
                    public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){
                        if(r.isForMainFrame()&&open){
                            try{slowPage.await(6,java.util.concurrent.TimeUnit.SECONDS);}
                            catch(InterruptedException e){Thread.currentThread().interrupt();}
                        }
                        String html="<div id=duty data-person='1-2' data-required='1'><form id=arrival>"+
                            "<input name=csrfmiddlewaretoken value=test>"+
                            (open?"<input name=close value=9>":"")+"</form></div>";
                        return new WebResourceResponse("text/html","UTF-8",new ByteArrayInputStream(html.getBytes()));
                    }
                    public void onPageStarted(WebView w,String url,android.graphics.Bitmap icon){client.onPageStarted(w,url,icon);}
                    public void onPageFinished(WebView w,String url){client.onPageFinished(w,url);}
                });
                prefs.edit().putBoolean(ACCOUNT,true).apply();
                find(Button.class,"Try again").performClick();
            });
            waitFor("slow page progress",()->{
                boolean[] shown={false};
                ui(()->shown[0]=find(ProgressBar.class,null).isShown());
                return shown[0];
            });
            slowPage.countDown();
            waitFor("automatic duty start",()->ShiftService.running&&"9".equals(ShiftService.current));
            ui(()->{if(find(ProgressBar.class,null).isShown())throw new AssertionError("stuck progress");});
            java.util.concurrent.atomic.AtomicBoolean themed=new java.util.concurrent.atomic.AtomicBoolean();
            ui(()->web.evaluateJavascript("document.body.classList.contains('Indigo')",s->themed.set("true".equals(s))));
            waitFor("theme persisted on retry",themed::get);
            ui(()->screen.startService(new Intent(screen,ShiftService.class).setAction("stop")));
            waitFor("notification stop revokes consent",()->!ShiftService.running&&!prefs.getBoolean(ACCOUNT,true));
            ui(()->web.loadUrl(PAGE+"?declined"));
            SystemClock.sleep(2500);
            if(ShiftService.running)throw new AssertionError("restarted without consent");
            prefs.edit().putBoolean(ACCOUNT,true).apply();
            ui(()->web.loadUrl(PAGE+"?again"));
            waitFor("authorized resume",()->ShiftService.running);
            open=false;
            ui(()->web.loadUrl(PAGE+"?checkout"));
            waitFor("checkout stops service",()->!ShiftService.running);
            if(!prefs.getBoolean(ACCOUNT,false))throw new AssertionError("checkout erased consent");
            result.putString("outcome","EAGLE_PASS");
        }catch(Throwable t){result.putString("error",android.util.Log.getStackTraceString(t));}
        finish(Activity.RESULT_OK,result);
    }
}

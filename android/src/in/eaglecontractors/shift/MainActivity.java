package in.eaglecontractors.shift;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.net.URI;
import java.util.*;

public class MainActivity extends Activity {
    private static final String ATTENDANCE="/mobileattendance/";
    private String csrf,origin, shift="", key="";
    private WebView web;
    private OfficeFiles files;
    private boolean locked,checking;
    private void lock(){
        locked=true;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        findViewById(android.R.id.content).setVisibility(View.INVISIBLE);
    }
    private void authenticate(int action){
        if(checking)return;
        Intent verify=getSystemService(KeyguardManager.class)
            .createConfirmDeviceCredentialIntent("Unlock Eagle","Use your device screen lock");
        if(verify==null){
            toast("Set up a screen lock in Android Settings first.");
            if(locked)finishAndRemoveTask();
            return;
        }
        checking=true;
        startActivityForResult(verify,action);
    }
    private static final String[] THEMES={"Company","Ocean","Indigo","Forest","Amber"};
    private void applyTheme(){
        String theme=getPreferences(0).getString("theme","Company");
        if(!Arrays.asList(THEMES).contains(theme)||web==null||!trusted(web.getUrl()))return;
        web.evaluateJavascript("(()=>{const b=document.body;if(!b)return;"+
            "const colors=['Ocean','Indigo','Amber','Forest'];"+
            "if(!b.dataset.originalTheme)b.dataset.originalTheme=colors.find(c=>b.classList.contains(c))||'Ocean';"+
            "b.classList.remove(...colors);b.classList.add('"+theme+"'==='Company'?b.dataset.originalTheme:'"+theme+"')})()",null);
    }
    private void chooseTheme(){
        int selected=Arrays.asList(THEMES).indexOf(getPreferences(0).getString("theme","Company"));
        new AlertDialog.Builder(this).setTitle("Workspace colour on this phone")
            .setSingleChoiceItems(THEMES,selected,(dialog,i)->{
                getPreferences(0).edit().putString("theme",THEMES[i]).apply();
                applyTheme();dialog.dismiss();
            }).show();
    }
    private void printPage(){
        if(web==null||!trusted(web.getUrl()))return;
        android.print.PrintManager manager=getSystemService(android.print.PrintManager.class);
        if(manager==null){toast("Printing unavailable.");return;}
        manager.print("Eagle",web.createPrintDocumentAdapter("Eagle"),null);
    }
    protected void onActivityResult(int code,int result,Intent data){
        super.onActivityResult(code,result,data);
        if(code==31||code==32){
            checking=false;
            if(result!=RESULT_OK){if(locked)finishAndRemoveTask();return;}
            boolean enabled=code==31||!getPreferences(0).getBoolean("protect",false);
            getPreferences(0).edit().putBoolean("protect",enabled).apply();
            locked=false;
            findViewById(android.R.id.content).setVisibility(View.VISIBLE);
            if(enabled)getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
            else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
            if(code==32)toast(enabled?"App lock enabled":"App lock disabled");
            return;
        }
        if(files!=null)files.result(code,result,data);
    }
    private void payslips(WebView view){
        String address=view.getUrl();
        if(!trusted(address)||!"/payslips/".equals(Uri.parse(address).getPath()))return;
        view.evaluateJavascript("(()=>{let ids=[...document.querySelectorAll('input[name=selected]:checked')].map(e=>e.value);return document.querySelector('input[name=csrfmiddlewaretoken]').value+':'+ids.join(',')})()",value->{
            if(view!=web||!address.equals(view.getUrl()))return;
            String[] parts=value.replace("\"","").split(":",-1);
            if(parts.length!=2||!parts[0].matches("[a-zA-Z0-9]+")||!parts[1].matches("[0-9,]+")||parts[1].split(",").length>200){
                toast("Select 1 to 200 records.");return;
            }
            files.save(address,"attachment; filename=payslips.pdf","application/pdf",
                "selected="+parts[1].replace(",","&selected="),parts[0]);
        });
    }
    private Button sharing;
    private LinearLayout problem;
    private TextView explanation;
    private boolean failed;
    private ProgressBar pageProgress;
    private boolean loading;
    private final Runnable revealProgress=()->{
        if(loading&&!failed&&web!=null)pageProgress.setVisibility(View.VISIBLE);
    };
    private void beginLoading(){
        if(loading)return;
        failed=false;loading=true;
        problem.setVisibility(View.GONE);web.setVisibility(View.VISIBLE);
        pageProgress.setProgress(8);
        ui.postDelayed(revealProgress,150);
    }
    private void navigate(String address){
        // WebView can dispatch onPageStarted only after a slow response arrives.
        beginLoading();
        web.loadUrl(address);
    }
    private void finishLoading(){
        loading=false;
        ui.removeCallbacks(revealProgress);
        if(pageProgress!=null)pageProgress.setVisibility(View.INVISIBLE);
    }
    private void connectionError(String message){
        finishLoading();failed=true;
        if(problem==null||web==null)return;
        web.setVisibility(View.GONE);
        explanation.setText(origin+"\n\n"+message);
        problem.setVisibility(View.VISIBLE);
    }
    private void changeServer(){
        if(ShiftService.running){toast("Stop sharing before changing servers.");return;}
        key=shift="";required=auto=false;files.cancel();
        finishLoading();
        WebView old=web;
        web=null;sharing=null;problem=null;
        old.stopLoading();((ViewGroup)old.getParent()).removeView(old);old.destroy();
        getPreferences(0).edit().remove("server").apply();
        CookieManager.getInstance().removeAllCookies(null);
        setup();
    }
    private TextView status;
    private Runnable permissionResult;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final Runnable refresh=new Runnable(){
        public void run(){update();ui.postDelayed(this,1500);}
    };

    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private LinearLayout layout(){
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xff102540);
        root.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),
                         i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());
            return i;
        });
        setContentView(root);
        return root;
    }
    private TextView text(String s,int size){
        TextView t=new TextView(this);t.setText(s);t.setTextSize(size);
        t.setTextColor(Color.WHITE);t.setPadding(dp(14),dp(10),dp(14),dp(10));return t;
    }
    private Button button(String s, View.OnClickListener click){
        Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(Color.WHITE);
        b.setBackground(panel(0xff087f78,12));b.setTextSize(14);b.setMinWidth(0);b.setMinimumWidth(0);
        b.setPadding(dp(14),dp(9),dp(14),dp(9));b.setMinHeight(dp(46));
        b.setOnClickListener(click);return b;
    }
    public void onCreate(Bundle state){
        super.onCreate(state);
        origin=getPreferences(0).getString("server","");
        if(origin.isEmpty())setup();else open();
        if(getPreferences(0).getBoolean("protect",false))lock();
    }
    private GradientDrawable panel(int color,int radius){
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(color);bg.setCornerRadius(dp(radius));return bg;
    }
    private LinearLayout content(LinearLayout root){
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout stack=new LinearLayout(this);
        stack.setOrientation(LinearLayout.VERTICAL);stack.setGravity(Gravity.CENTER);
        stack.setPadding(dp(22),dp(28),dp(22),dp(28));
        scroll.addView(stack,new ScrollView.LayoutParams(-1,-2));
        return stack;
    }
    private TextView title(String s){
        TextView heading=text(s,26);heading.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        heading.setLetterSpacing(-.03f);heading.setGravity(Gravity.CENTER);return heading;
    }
    private void setup(){
        LinearLayout shell=layout();
        shell.setBackground(new GradientDrawable(GradientDrawable.Orientation.TL_BR,
            new int[]{0xff102540,0xff102540,0xff104550}));
        LinearLayout root=content(shell);
        ImageView mark=new ImageView(this);mark.setImageResource(R.drawable.eagle);
        mark.setBackground(panel(0xff102540,18));mark.setClipToOutline(true);
        root.addView(mark,dp(68),dp(68));
        TextView brand=text("EAGLE SHIFT",13);brand.setLetterSpacing(.16f);
        brand.setTextColor(0xff80e6da);root.addView(brand);
        root.addView(title("Connect your office"));
        TextView intro=text("Enter the secure address provided by your office. The server must be online.",15);
        intro.setGravity(Gravity.CENTER);intro.setTextColor(0xffcedeef);root.addView(intro);
        TextView label=text("Office address",14);root.addView(label,-1,-2);
        EditText field=new EditText(this);field.setTextColor(0xff102540);field.setSingleLine();
        field.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);
        field.setId(View.generateViewId());label.setLabelFor(field.getId());
        field.setTextSize(15);field.setPadding(dp(14),dp(16),dp(14),dp(16));field.setBackground(panel(Color.WHITE,12));
        field.setText(origin.isEmpty()?"https://fleet.eaglecontractors.in":origin);
        root.addView(field,-1,-2);
        root.addView(new Space(this),1,dp(14));
        root.addView(button("Connect",v->{
            try{
                URI uri=new URI(field.getText().toString().trim());
                if(!"https".equals(uri.getScheme())||uri.getHost()==null||uri.getUserInfo()!=null||
                    uri.getQuery()!=null||uri.getFragment()!=null||!uri.getPath().matches("/?")||
                    (uri.getPort()!=-1&&uri.getPort()!=443))throw new IllegalArgumentException();
                origin="https://"+uri.getHost().toLowerCase(Locale.ROOT);
                getPreferences(0).edit().putString("server",origin).apply();open();
            }catch(Exception e){field.setError("Enter an HTTPS hostname without a path.");}
        }),-1,-2);
        TextView tip=text("Use HTTPS. A Windows demo address works only on that PC.",13);
        tip.setTextColor(0xffbed0e3);tip.setGravity(Gravity.CENTER);root.addView(tip);
    }
    private boolean trusted(String url){
        return url!=null&&(url.equals(origin)||url.startsWith(origin+"/"));
    }
    private boolean attendance(){return web!=null&&trusted(web.getUrl())&&ATTENDANCE.equals(Uri.parse(web.getUrl()).getPath());}
    private boolean allowed(String p){return checkSelfPermission(p)==PackageManager.PERMISSION_GRANTED;}
    private void ask(String[] permissions,Runnable done){
        if(permissionResult!=null){toast("Finish the current permission request first.");return;}
        permissionResult=done;requestPermissions(permissions,10);
    }
    public void onRequestPermissionsResult(int code,String[] p,int[] results){
        super.onRequestPermissionsResult(code,p,results);
        Runnable done=permissionResult;permissionResult=null;if(done!=null)done.run();
    }
    private void toast(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
    private void open(){
        LinearLayout root=layout();
        LinearLayout bar=new LinearLayout(this);bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(2),dp(5),dp(6),dp(5));
        status=text("Eagle Shift",14);status.setMaxLines(2);status.setEllipsize(android.text.TextUtils.TruncateAt.END);
        status.setOnClickListener(v->{
            if(ShiftService.running||!shift.isEmpty())startActivity(new Intent(android.provider.Settings.ACTION_LOCATION_SOURCE_SETTINGS));
            else menu(v);
        });
        bar.addView(status,new LinearLayout.LayoutParams(0,-2,1));
        sharing=button("Shift GPS",v->toggle());bar.addView(sharing);
        Button more=button("⋮",this::menu);more.setTextSize(21);more.setContentDescription("Office menu");
        more.setBackground(panel(0xff102540,8));bar.addView(more,dp(48),dp(48));root.addView(bar);
        // Reserve the space to keep controls still when navigation starts.
        pageProgress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        pageProgress.setProgressTintList(android.content.res.ColorStateList.valueOf(0xff65e4d2));
        pageProgress.setContentDescription("Loading office page");
        pageProgress.setVisibility(View.INVISIBLE);
        root.addView(pageProgress,-1,dp(3));
        problem=new LinearLayout(this);problem.setOrientation(LinearLayout.VERTICAL);
        root.addView(problem,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout help=content(problem);help.addView(title("Office unavailable"));
        explanation=text("",15);explanation.setGravity(Gravity.CENTER);help.addView(explanation);
        help.addView(button("Try again",v->navigate(origin+ATTENDANCE)),-1,-2);
        help.addView(new Space(this),1,dp(12));
        Button address=button("Change server",v->changeServer());
        address.setBackground(panel(0xff253f5b,12));help.addView(address,-1,-2);
        problem.setVisibility(View.GONE);
        files=new OfficeFiles(this,origin);
        web=new WebView(this);
        web.setDownloadListener((url,agent,disposition,type,size)->{
            finishLoading();
            if(trusted(url)&&trusted(web.getUrl()))files.save(url,disposition,type,null,null);
            else toast("Only office downloads are allowed.");
        });
        root.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setGeolocationEnabled(true);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUserAgentString(s.getUserAgentString()+" EagleShift/1");
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient(){
            public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest r){
                if(r.isForMainFrame()&&trusted(view.getUrl())){
                    if("eagle://print".equals(r.getUrl().toString())){printPage();return true;}
                    if("eagle://payslips".equals(r.getUrl().toString())){payslips(view);return true;}
                }
                return !trusted(r.getUrl().toString());
            }
            public void onPageStarted(WebView view,String url,android.graphics.Bitmap icon){
                if(view!=web)return;
                beginLoading();
                shift="";key="";auto=required=false;
                if(url.startsWith(origin+"/login/")||url.startsWith(origin+"/logout/"))stopTracking();
            }
            public void onReceivedHttpError(WebView view,WebResourceRequest r,WebResourceResponse response){
                if(view!=web||!r.isForMainFrame())return;
                if(response.getStatusCode()>=500){
                    connectionError("The server returned "+response.getStatusCode()+". Check that the office PC is awake, the server window is open and the tunnel is connected.");
                }else if(response.getStatusCode()==403&&"GET".equals(r.getMethod())&&r.getUrl().toString().equals(origin+ATTENDANCE)){
                    stopTracking();navigate(origin+"/?overview=1");
                }
            }
            public void onReceivedError(WebView view,WebResourceRequest r,WebResourceError e){
                if(view!=web||!r.isForMainFrame())return;
                connectionError(e.getErrorCode()==ERROR_FAILED_SSL_HANDSHAKE?
                    "Secure connection failed. Confirm the address and certificate with your office.":
                    "Check your internet and the office address. The office PC and its HTTPS tunnel must both be running.");
            }
            public void onReceivedSslError(WebView view,SslErrorHandler handler,android.net.http.SslError error){
                handler.cancel();
                if(view==web&&error.getUrl().equals(view.getUrl()))
                    connectionError("The certificate is not valid. Ask your office to fix HTTPS before signing in.");
            }
            public void onPageFinished(WebView view,String url){
                if(view!=web||failed||!trusted(url)||!url.equals(view.getUrl()))return;
                finishLoading();
                if(url.startsWith(origin+"/login/")){stopTracking();view.clearHistory();}
                if(attendance())view.clearHistory();
                applyTheme();
                view.evaluateJavascript("window.print=()=>location.href='eagle://print';if(location.pathname==='/payslips/'){let f=document.querySelector('main form[method=post]');if(f)f.onsubmit=e=>{e.preventDefault();location.href='eagle://payslips'}}",null);
                if(!attendance())return;
                view.evaluateJavascript("(()=>{const d=document.querySelector('#duty'),e=document.querySelector('#arrival input[name=close]');return d?[d.dataset.person,d.dataset.required,e?e.value:0,document.querySelector('#arrival input[name=csrfmiddlewaretoken]').value].join(':'):''})()",value->{
                    if(!attendance()||web!=view||!url.equals(view.getUrl())||failed)return;
                    String info=value.replace("\"","");
                    if(!info.matches("[0-9]+-[0-9]+:[01]:[0-9]+:[a-zA-Z0-9]+")){
                        stopTracking();
                        if(value.equals("\"\""))navigate(origin+"/?overview=1");
                        return;
                    }
                    String[] fields=info.split(":");
                    csrf=fields[3];shift=fields[2];required=fields[1].equals("1");
                    key=origin+":"+fields[0];
                    if(ShiftService.running&&(!key.equals(ShiftService.account)||!shift.equals(ShiftService.current)))stopTracking();
                    auto=required&&!shift.equals("0")&&!ShiftService.running;
                    attempt();
                    update();
                });
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            public void onProgressChanged(WebView view,int percent){
                if(view!=web||failed||percent>=100)return;
                beginLoading();
                pageProgress.setProgress(Math.max(pageProgress.getProgress(),percent),true);
            }
            public boolean onShowFileChooser(WebView view,ValueCallback<Uri[]> reply,FileChooserParams params){
                return view==web&&trusted(view.getUrl())&&files.choose(reply,params);
            }
            public void onGeolocationPermissionsShowPrompt(String host,GeolocationPermissions.Callback cb){
                if(!trusted(host)||permissionResult!=null){cb.invoke(host,false,false);return;}
                if(!getSystemService(android.location.LocationManager.class).isProviderEnabled("gps")){
                    toast("Turn on location from the menu, then retry the geotag.");
                }
                Runnable done=()->cb.invoke(host,allowed(Manifest.permission.ACCESS_FINE_LOCATION),false);
                if(allowed(Manifest.permission.ACCESS_FINE_LOCATION))done.run();
                else ask(locationPermissions(),done);
            }
            public void onPermissionRequest(PermissionRequest req){
                if(permissionResult!=null||!trusted(req.getOrigin().toString())||!Arrays.asList(req.getResources()).contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE)){
                    req.deny();return;
                }
                WebView owner=web;
                Runnable done=()->{
                    if(web!=null&&web==owner&&allowed(Manifest.permission.CAMERA)&&trusted(web.getUrl()))req.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
                    else req.deny();
                };
                if(allowed(Manifest.permission.CAMERA))done.run();else ask(new String[]{Manifest.permission.CAMERA},done);
            }
        });
        update();navigate(origin+ATTENDANCE);
    }
    private String[] locationPermissions(){return new String[]{Manifest.permission.ACCESS_COARSE_LOCATION,Manifest.permission.ACCESS_FINE_LOCATION};}
    private void menu(View view){
        PopupMenu popup=new PopupMenu(this,view);
        for(String label:new String[]{"Workspace","Attendance","My ID","Print / Save PDF","Refresh","Location settings","App permissions","Theme",getPreferences(0).getBoolean("protect",false)?"Disable app lock":"Enable app lock","Server"})popup.getMenu().add(label);
        popup.setOnMenuItemClickListener(item->{
            switch(item.getTitle().toString()){
                case "Theme":chooseTheme();break;
                case "Enable app lock":case "Disable app lock":authenticate(32);break;
                case "Workspace":navigate(origin+"/?overview=1");break;
                case "Print / Save PDF":printPage();break;
                case "Attendance":navigate(origin+ATTENDANCE);break;
                case "My ID":navigate(origin+"/myid/");break;
                case "Refresh":beginLoading();web.reload();break;
                case "Location settings":startActivity(new Intent(android.provider.Settings.ACTION_LOCATION_SOURCE_SETTINGS));break;
                case "App permissions":startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getPackageName())));break;
                default:
                    changeServer();
            }
            return true;
        });popup.show();
    }
    private boolean required,auto;
    private SharedPreferences prefs(){return getSharedPreferences("duty",0);}
    private void attempt(){
        if(locked||!auto||!hasWindowFocus()||!attendance()||permissionResult!=null)return;
        auto=false;
        if(!prefs().contains(key))toggle();
        else if(prefs().getBoolean(key,false))authorize();
    }
    private void toggle(){
        if(ShiftService.running){ShiftService.disable(this);stopTracking();return;}
        if(!attendance()||shift.isEmpty()){navigate(origin+ATTENDANCE);return;}
        if(shift.equals("0")&&!required){toast("Check in first.");return;}
        if(shift.equals("0")&&prefs().getBoolean(key,false)){
            prefs().edit().putBoolean(key,false).apply();update();return;
        }
        String selected=key;
        new AlertDialog.Builder(this).setTitle(required?"Share GPS automatically on duty?":"Share this shift’s route?")
            .setMessage(origin+" will receive precise locations about every 30 seconds while checked in, including with the screen locked. "+(required?"Applies to this and future shifts for your account. Missing GPS leaves attendance pending. ":"")+"Authorized staff can replay seven days. Backups may retain points longer. Offline points wait in memory. Stop sharing also disables automatic sharing.")
            .setNegativeButton("Not now",(d,w)->prefs().edit().putBoolean(selected,false).apply())
            .setPositiveButton("Allow",(d,w)->{
                if(!selected.equals(key))return;
                if(required)prefs().edit().putBoolean(key,true).apply();
                authorize();
            }).show();
    }
    private void authorize(){
        String selected=key,id=shift;
        ArrayList<String> perms=new ArrayList<>();
        if(!allowed(Manifest.permission.ACCESS_FINE_LOCATION))perms.addAll(Arrays.asList(locationPermissions()));
        if(Build.VERSION.SDK_INT>=33&&!allowed(Manifest.permission.POST_NOTIFICATIONS))perms.add(Manifest.permission.POST_NOTIFICATIONS);
        Runnable start=()->{
            if(locked||!attendance()||!selected.equals(key)||!id.equals(shift)||shift.equals("0"))return;
            if(!allowed(Manifest.permission.ACCESS_FINE_LOCATION)||!getSystemService(NotificationManager.class).areNotificationsEnabled()){
                toast("Turn on precise location and notifications in App settings, then tap Shift GPS.");return;
            }
            try{startForegroundService(new Intent(this,ShiftService.class).putExtra("origin",origin)
                .putExtra("shift",shift).putExtra("account",key).putExtra("csrf",csrf));}
            catch(RuntimeException e){toast("Unable to start. Keep the app open and check permissions.");}
        };
        if(perms.isEmpty())start.run();else ask(perms.toArray(new String[0]),start);
    }
    private void stopTracking(){
        auto=false;stopService(new Intent(this,ShiftService.class));update();
    }
    private void update(){
        if(sharing==null)return;
        sharing.setVisibility(ShiftService.running||!shift.isEmpty()?View.VISIBLE:View.GONE);
        boolean armed=shift.equals("0")&&required&&prefs().getBoolean(key,false);
        status.setText(ShiftService.running?ShiftService.message:armed?"GPS starts at check-in":
            required&&!shift.isEmpty()&&!shift.equals("0")?"Pending · enable GPS":shift.isEmpty()?"Eagle Shift":"GPS sharing off");
        sharing.setText(ShiftService.running?"Stop sharing":armed?"Disable auto":"Shift GPS");
    }
    public void onWindowFocusChanged(boolean focused){
        super.onWindowFocusChanged(focused);
        if(focused)attempt();
    }
    protected void onStop(){
        super.onStop();
        if(!checking&&getPreferences(0).getBoolean("protect",false))lock();
    }
    protected void onResume(){
        super.onResume();
        if(locked&&!isFinishing())authenticate(31);
        ui.post(refresh);
    }
    protected void onPause(){ui.removeCallbacks(refresh);super.onPause();}
    protected void onDestroy(){finishLoading();if(files!=null)files.cancel();if(web!=null)web.destroy();super.onDestroy();}
    public void onBackPressed(){if(web!=null&&web.canGoBack())web.goBack();else super.onBackPressed();}
}

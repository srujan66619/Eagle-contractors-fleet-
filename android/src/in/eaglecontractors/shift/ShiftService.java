package in.eaglecontractors.shift;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.location.*;
import android.os.*;
import android.provider.Settings;
import android.webkit.CookieManager;
import java.io.*;
import java.net.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

public class ShiftService extends Service implements LocationListener {
    static volatile boolean running;
    static volatile String current="",message="",account="";
    static void disable(Context c){
        if(!account.isEmpty())c.getSharedPreferences("duty",0).edit().putBoolean(account,false).apply();
    }
    private static final String CHANNEL="duty";
    private static final int FLAGS=PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private final ArrayDeque<JSONObject> queue=new ArrayDeque<>();
    private LocationManager gps;
    private NotificationManager notices;
    private String origin,id,cookie,csrf;
    private boolean alive,busy,again,offline;
    private long last,started,reminder;
    public IBinder onBind(Intent intent){return null;}
    private Notification notice(String label,boolean settings){
        Intent open=settings?new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS):new Intent(this,MainActivity.class);
        PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,ShiftService.class).setAction("stop"),FLAGS);
        return new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.pin)
            .setContentTitle("Eagle Shift · Duty GPS").setContentText(label)
            .setContentIntent(PendingIntent.getActivity(this,0,open,FLAGS))
            .setOngoing(true).setOnlyAlertOnce(true).setVisibility(Notification.VISIBILITY_PRIVATE)
            .addAction(new Notification.Action.Builder(null,"Stop sharing",stop).build()).build();
    }
    private boolean permitted(){
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED
            && notices.areNotificationsEnabled() && notices.getNotificationChannel(CHANNEL).getImportance()!=0;
    }
    public int onStartCommand(Intent intent,int flags,int startId){
        if(intent==null||"stop".equals(intent.getAction())){
            disable(this);stopSelf();return START_NOT_STICKY;
        }
        if(alive)return START_NOT_STICKY;
        origin=intent.getStringExtra("origin");id=intent.getStringExtra("shift");
        cookie=CookieManager.getInstance().getCookie(origin+"/");
        csrf=intent.getStringExtra("csrf");
        notices=getSystemService(NotificationManager.class);
        notices.createNotificationChannel(new NotificationChannel(CHANNEL,"Duty location",NotificationManager.IMPORTANCE_DEFAULT));
        gps=getSystemService(LocationManager.class);
        try{
            startForeground(11,notice("Checking GPS",false));
            if(!permitted()||cookie==null){stopSelf();return START_NOT_STICKY;}
            started=SystemClock.elapsedRealtime();
            gps.requestLocationUpdates(LocationManager.GPS_PROVIDER,30000,0,this);
            current=id;account=intent.getStringExtra("account");alive=running=true;
            tick.run();
        }catch(RuntimeException e){stopSelf();}
        return START_NOT_STICKY;
    }
    private final Runnable tick=new Runnable(){
        public void run(){
            if(!alive)return;
            if(!permitted()||SystemClock.elapsedRealtime()-started>=86400000){stopSelf();return;}
            sync();main.postDelayed(this,30000);
        }
    };
    public void onLocationChanged(Location fix){
        long elapsed=fix.getElapsedRealtimeNanos()/1000000;
        if(!alive||elapsed<started||elapsed<=last||!fix.hasAccuracy()||fix.getAccuracy()>100000)return;
        try{
            JSONObject point=new JSONObject().put("time",fix.getTime())
                .put("latitude",String.format(Locale.US,"%.6f",fix.getLatitude()))
                .put("longitude",String.format(Locale.US,"%.6f",fix.getLongitude()))
                .put("accuracy",(int)Math.ceil(fix.getAccuracy()));
            if(queue.size()>=2880&&!busy)queue.removeFirst();
            if(queue.size()<2880)queue.addLast(point);
            last=elapsed;sync();
        }catch(JSONException ignored){}
    }
    public void onProviderEnabled(String provider){sync();}
    public void onProviderDisabled(String provider){last=0;sync();}
    public void onStatusChanged(String provider,int status,Bundle extras){}
    private void sync(){
        if(!alive)return;
        long clock=SystemClock.elapsedRealtime();
        boolean off=!gps.isProviderEnabled(LocationManager.GPS_PROVIDER);
        String state=off?"GPS off":last==0||clock-last>150000?"No fix":"Sharing";
        message=off?"Pending · tap to enable location":offline?"Offline · retrying":state.equals("Sharing")?"Sharing duty GPS":"Waiting for GPS";
        notices.notify(11,notice(message,off));
        boolean remind=off||state.equals("No fix")&&clock-started>=150000;
        if(remind&&(reminder==0||clock-reminder>=300000)){
            reminder=clock;notices.cancel(12);notices.notify(12,notice(off?"Turn on location to resume attendance":"No GPS fix. Check location and move outdoors.",true));
        }else if(!remind){reminder=0;notices.cancel(12);}
        if(busy){again=true;return;}
        JSONArray batch=new JSONArray();
        for(JSONObject point:queue){batch.put(point);if(batch.length()==120)break;}
        busy=true;
        io.execute(()->{
            int code=post(state,batch);
            main.post(()->{
                if(!alive)return;
                busy=false;
                if(code==204||code==400){
                    for(int i=0;i<batch.length();i++)queue.removeFirst();
                    if(code==400)notices.notify(13,notice("GPS rejected. Check automatic phone time.",false));
                }else if(code>=300&&code<500&&code!=429&&code!=408){stopSelf();return;}
                boolean recovered=offline&&code==204;
                offline=code!=204;
                if(again||recovered||(!offline&&!queue.isEmpty())){again=false;sync();}
            });
        });
    }
    private int post(String state,JSONArray batch){
        HttpURLConnection conn=null;
        try{
            conn=(HttpURLConnection)new URL(origin+"/mobileattendance/"+id+"/track/").openConnection();
            conn.setInstanceFollowRedirects(false);conn.setConnectTimeout(10000);conn.setReadTimeout(10000);
            conn.setRequestMethod("POST");conn.setDoOutput(true);
            conn.setRequestProperty("Cookie",cookie);conn.setRequestProperty("Origin",origin);
            conn.setRequestProperty("X-CSRFToken",csrf);conn.setRequestProperty("Content-Type","application/json");
            byte[] data=new JSONObject().put("state",state).put("points",batch).toString().getBytes("UTF-8");
            try(OutputStream out=conn.getOutputStream()){out.write(data);}
            return conn.getResponseCode();
        }catch(Exception e){return -1;}
        finally{if(conn!=null)conn.disconnect();}
    }
    public void onDestroy(){
        main.removeCallbacksAndMessages(null);
        if(alive){
            alive=running=false;account=current="";
            gps.removeUpdates(this);notices.cancel(12);notices.cancel(13);
            io.execute(()->post("Stopped",new JSONArray()));
        }
        io.shutdown();stopForeground(true);super.onDestroy();
    }
}

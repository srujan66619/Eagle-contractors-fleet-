package in.eaglecontractors.shift;

import android.app.Activity;
import android.content.*;
import android.net.Uri;
import android.webkit.*;
import android.widget.Toast;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;

/** Android's system picker grants access to only the chosen files. */
final class OfficeFiles {
    private static final int OPEN=21,SAVE=22;
    private final Activity activity;
    private final String origin;
    private ValueCallback<Uri[]> pending;
    private String url,body,csrf;
    OfficeFiles(Activity activity,String origin){this.activity=activity;this.origin=origin;}
    private void tell(String s){
        activity.runOnUiThread(()->Toast.makeText(activity,s,Toast.LENGTH_LONG).show());
    }
    void cancel(){
        if(pending!=null)pending.onReceiveValue(null);
        pending=null;url=body=csrf=null;
    }
    boolean choose(ValueCallback<Uri[]> reply, WebChromeClient.FileChooserParams params){
        if(pending!=null)return false;
        Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE,
                params.getMode()==WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE);
        pending=reply;
        try{activity.startActivityForResult(pick,OPEN);}
        catch(ActivityNotFoundException e){cancel();tell("Install a document picker to select a file.");}
        return true;
    }
    void save(String address,String disposition,String type,String form,String token){
        if(url!=null||!address.startsWith(origin+"/"))return;
        String mime=type!=null&&type.contains("/")?type.split(";")[0]:"application/octet-stream";
        String name=URLUtil.guessFileName(address,disposition,mime).replaceAll("[^a-zA-Z0-9._-]","_");
        url=address;body=form;csrf=token;
        try{
            activity.startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE).setType(mime).putExtra(Intent.EXTRA_TITLE,name),SAVE);
        }catch(ActivityNotFoundException e){cancel();tell("Document picker unavailable.");}
    }
    private boolean document(Uri uri){
        return uri!=null&&"content".equals(uri.getScheme())&&uri.getAuthority()!=null&&
            !uri.getAuthority().startsWith(activity.getPackageName());
    }
    void result(int request,int result,Intent data){
        boolean valid=result==Activity.RESULT_OK&&data!=null;
        if(request==OPEN&&pending!=null){
            ArrayList<Uri> files=new ArrayList<>();
            if(valid){
                ClipData clip=data.getClipData();
                if(clip!=null){
                    for(int i=0;i<clip.getItemCount();i++){
                        Uri uri=clip.getItemAt(i).getUri();
                        if(document(uri))files.add(uri);
                    }
                }else if(document(data.getData()))files.add(data.getData());
            }
            pending.onReceiveValue(files.isEmpty()?null:files.toArray(new Uri[0]));
            pending=null;
        }else if(request==SAVE&&url!=null){
            String address=url,form=body,token=csrf;
            url=body=csrf=null;
            if(!valid||!document(data.getData()))return;
            Uri dest=data.getData();
            String cookie=CookieManager.getInstance().getCookie(address);
            new Thread(()->download(address,form,token,cookie,dest)).start();
        }
    }
    private void download(String address,String form,String token,String cookie,Uri dest){
        HttpURLConnection connection=null;
        try{
            connection=(HttpURLConnection)new URL(address).openConnection();
            connection.setInstanceFollowRedirects(false);
            connection.setConnectTimeout(15000);connection.setReadTimeout(30000);
            connection.setRequestProperty("Cookie",cookie);
            if(form!=null){
                connection.setDoOutput(true);
                connection.setRequestProperty("Content-Type","application/x-www-form-urlencoded");
                connection.setRequestProperty("Origin",origin);
                connection.setRequestProperty("X-CSRFToken",token);
                try(OutputStream stream=connection.getOutputStream()){stream.write(form.getBytes("UTF-8"));}
            }
            String disposition=connection.getHeaderField("Content-Disposition");
            if(connection.getResponseCode()!=200||disposition==null||!disposition.startsWith("attachment"))
                throw new IOException();
            try(InputStream in=connection.getInputStream();
                OutputStream out=activity.getContentResolver().openOutputStream(dest,"wt")){
                byte[] buf=new byte[16384];
                int count;
                while((count=in.read(buf))!=-1)out.write(buf,0,count);
            }
            tell("File saved.");
        }catch(Exception e){tell("Save failed. Check your login and connection. Discard any partial file.");}
        finally{if(connection!=null)connection.disconnect();}
    }
}

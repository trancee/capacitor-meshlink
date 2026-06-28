package ch.trancee.meshlink;

import com.getcapacitor.Logger;

public class MeshLink {

    public String echo(String value) {
        Logger.info("Echo", value);
        return value;
    }
}

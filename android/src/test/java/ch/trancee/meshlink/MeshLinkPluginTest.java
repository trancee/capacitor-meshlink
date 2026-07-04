package ch.trancee.meshlink;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;

import com.getcapacitor.annotation.CapacitorPlugin;
import org.junit.Test;

/**
 * Local unit test, which will execute on the development machine (host).
 *
 * @see <a href="http://d.android.com/tools/testing">Testing documentation</a>
 */
public class MeshLinkPluginTest {

    @Test
    public void pluginAnnotation_declaresExpectedJsName() {
        CapacitorPlugin annotation = MeshLinkPlugin.class.getAnnotation(CapacitorPlugin.class);

        assertNotNull("MeshLinkPlugin must be annotated with @CapacitorPlugin", annotation);
        assertEquals("MeshLink", annotation.name());
    }
}

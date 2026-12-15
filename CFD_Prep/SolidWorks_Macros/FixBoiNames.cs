using System;
using System.IO;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

public class FixBoiNames {
    public static void Run(string swDir) {
        Type t = Type.GetTypeFromProgID("SldWorks.Application");
        ISldWorks sw = (ISldWorks)Activator.CreateInstance(t);
        try {
            sw.Visible = false;
            foreach (string name in new string[]{
                "OptionA_3D_CaseA_Baseline_Domain.SLDPRT",
                "OptionA_3D_CaseB_DeltaVG_Domain.SLDPRT",
                "OptionA_3D_CaseC_SerratedVG_Domain.SLDPRT",
                "OptionA_3D_CaseD_HybridVG_Domain.SLDPRT",
                "OptionB_3D_CaseA_Baseline_Tunnel.SLDPRT"
            }) {
                string fp = Path.Combine(swDir, name);
                int e=0, w=0;
                IModelDoc2 doc = (IModelDoc2)sw.OpenDoc6(fp, 1, 0, "", ref e, ref w);
                IPartDoc part = (IPartDoc)doc;
                foreach (object bo in (object[])part.GetBodies2(0, true)) {
                    IBody2 b = (IBody2)bo;
                    if (b.Name == "boi_wake") {
                        int idx = 1;
                        int okCount = 0;
                        foreach (object fo in (object[])b.GetFaces()) {
                            IFace2 f = (IFace2)fo;
                            // Clear any existing name or assign unique boi_wake_f1..f6
                            bool ok = part.SetEntityName(f, "boi_wake_f" + idx);
                            if (ok) okCount++;
                            idx++;
                        }
                        Console.WriteLine(name + " boi_wake faces renamed: " + okCount + "/6");
                    }
                }
                doc.Save3((int)swSaveAsOptions_e.swSaveAsOptions_Silent, ref e, ref w);
                string baseNoExt = Path.Combine(swDir, Path.GetFileNameWithoutExtension(name));
                doc.Extension.SaveAs(baseNoExt + ".x_t", (int)swSaveAsVersion_e.swSaveAsCurrentVersion, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, ref e, ref w);
                doc.Extension.SaveAs(baseNoExt + ".step", (int)swSaveAsVersion_e.swSaveAsCurrentVersion, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, ref e, ref w);
                sw.CloseDoc(doc.GetTitle());
            }
        } finally {
            try { sw.ExitApp(); } catch {}
        }
    }
}

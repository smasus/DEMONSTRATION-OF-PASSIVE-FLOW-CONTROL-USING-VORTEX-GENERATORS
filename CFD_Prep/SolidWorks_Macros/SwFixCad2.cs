using System;
using System.IO;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

public class SwFixCad2 {
    public static void Run(string swDir) {
        Type t = Type.GetTypeFromProgID("SldWorks.Application");
        ISldWorks sw = (ISldWorks)Activator.CreateInstance(t);
        try {
            sw.Visible = false;
            sw.SetUserPreferenceToggle((int)swUserPreferenceToggle_e.swInputDimValOnCreate, false);

            // 1. OptionA_3D_CaseA..D boi_wake expansion (with AddToDB = true) + face naming
            string[] optANames = new string[] {
                "OptionA_3D_CaseA_Baseline_Domain.SLDPRT",
                "OptionA_3D_CaseB_DeltaVG_Domain.SLDPRT",
                "OptionA_3D_CaseC_SerratedVG_Domain.SLDPRT",
                "OptionA_3D_CaseD_HybridVG_Domain.SLDPRT"
            };
            foreach (string name in optANames) {
                string fp = Path.Combine(swDir, name);
                int e=0, w=0;
                IModelDoc2 doc = (IModelDoc2)sw.OpenDoc6(fp, 1, 0, "", ref e, ref w);
                IPartDoc part = (IPartDoc)doc;

                IFeature bw = (IFeature)part.FeatureByName("boi_wake");
                IFeature skFeat = (IFeature)bw.GetFirstSubFeature();
                skFeat.Select2(false, 0);
                doc.EditSketch();
                doc.SketchManager.AddToDB = true;
                doc.SketchManager.DisplayWhenAdded = false;
                doc.Extension.SelectAll();
                doc.EditDelete();
                doc.SketchManager.CreateCornerRectangle(-0.020, -0.030, 0.0, 0.250, 0.060, 0.0);
                doc.SketchManager.AddToDB = false;
                doc.SketchManager.InsertSketch(true);
                doc.ForceRebuild3(false);

                foreach (object bo in (object[])part.GetBodies2(0, true)) {
                    IBody2 b = (IBody2)bo;
                    if (b.Name == "boi_wake") {
                        double[] bb = (double[])b.GetBodyBox();
                        Console.WriteLine(name + " boi_wake box(mm)=[" +
                            Math.Round(bb[0]*1000,1) + "," + Math.Round(bb[1]*1000,1) + "," + Math.Round(bb[2]*1000,1) + "]->[" +
                            Math.Round(bb[3]*1000,1) + "," + Math.Round(bb[4]*1000,1) + "," + Math.Round(bb[5]*1000,1) + "]");
                        int idx = 1;
                        foreach (object fo in (object[])b.GetFaces()) {
                            part.SetEntityName((IFace2)fo, idx == 1 ? "boi_wake" : ("boi_wake_" + idx));
                            idx++;
                        }
                    }
                }
                doc.Save3((int)swSaveAsOptions_e.swSaveAsOptions_Silent, ref e, ref w);
                string baseNoExt = Path.Combine(swDir, Path.GetFileNameWithoutExtension(name));
                doc.Extension.SaveAs(baseNoExt + ".x_t", (int)swSaveAsVersion_e.swSaveAsCurrentVersion, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, ref e, ref w);
                doc.Extension.SaveAs(baseNoExt + ".step", (int)swSaveAsVersion_e.swSaveAsCurrentVersion, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, ref e, ref w);
                sw.CloseDoc(doc.GetTitle());
            }

            // 2. Create clean NACA4412_Endplate_160mm_WithTapPorts.SLDPRT & binary STL
            // Align 8mm and 3mm bores at Z=4.125 mm (matching Wing STL!) and all 14 Ø1.5mm tap ports cleanly (U5 at 29.47, 9.65 -> 0.775 mm wall above 8mm bore!)
            string epSrc = Path.Combine(swDir, "NACA4412_Endplate_160mm.SLDPRT");
            string epDst = Path.Combine(swDir, "NACA4412_Endplate_160mm_WithTapPorts.SLDPRT");
            File.Copy(epSrc, epDst, true);
            {
                int e=0, w=0;
                IModelDoc2 doc = (IModelDoc2)sw.OpenDoc6(epDst, 1, 0, "", ref e, ref w);
                IPartDoc part = (IPartDoc)doc;

                // Rebuild Sketch1 cleanly: outer circle (55, 4, R=80) + 8mm bore (30, 4.125, R=4.0) + 3mm bore (84, 4.125, R=1.5)
                IFeature sk1 = (IFeature)part.FeatureByName("Sketch1");
                sk1.Select2(false, 0);
                doc.EditSketch();
                doc.SketchManager.AddToDB = true;
                doc.SketchManager.DisplayWhenAdded = false;
                doc.Extension.SelectAll();
                doc.EditDelete();
                doc.SketchManager.CreateCircleByRadius(0.055, 0.004, 0.0, 0.080);
                doc.SketchManager.CreateCircleByRadius(0.030, 0.004125, 0.0, 0.004);
                doc.SketchManager.CreateCircleByRadius(0.084, 0.004125, 0.0, 0.0015);

                // Add all 14 Ø1.5mm (R=0.00075 m) tap pass-through holes matching WindTunnel_Test_Matrix_and_PressureTaps.md Internal Duct Z
                double[,] taps = new double[,] {
                    { 2.42,  2.07}, // U1
                    { 6.43,  4.27}, // U2
                    {11.17,  6.06}, // U3
                    {17.20,  7.69}, // U4
                    {29.47,  9.65}, // U5 (coaxial with wing duct; 0.775 mm wall above 8mm bore!)
                    {41.82, 10.26}, // U6
                    {60.14,  9.42}, // U7
                    {78.28,  7.32}, // U8
                    {96.28,  4.20}, // U9
                    {110.56, 1.02}, // U10
                    { 6.74, -1.48}, // L1
                    {24.69, -1.65}, // L2
                    {53.93, -0.33}, // L3
                    {89.71,  0.99}  // L4
                };
                for (int i = 0; i < taps.GetLength(0); i++) {
                    doc.SketchManager.CreateCircleByRadius(taps[i,0] / 1000.0, taps[i,1] / 1000.0, 0.0, 0.00075);
                }
                doc.SketchManager.AddToDB = false;
                doc.SketchManager.InsertSketch(true);
                doc.ForceRebuild3(false);
                doc.Save3((int)swSaveAsOptions_e.swSaveAsOptions_Silent, ref e, ref w);

                // Export binary millimeter STL shifted to positive space (matching Print_Ready_STL convention)
                sw.SetUserPreferenceIntegerValue((int)swUserPreferenceIntegerValue_e.swExportStlUnits, (int)swLengthUnit_e.swMM);
                sw.SetUserPreferenceToggle((int)swUserPreferenceToggle_e.swSTLBinaryFormat, true);
                sw.SetUserPreferenceToggle((int)swUserPreferenceToggle_e.swSTLDontTranslateToPositive, false);
                sw.SetUserPreferenceIntegerValue((int)swUserPreferenceIntegerValue_e.swSTLQuality, (int)swSTLQuality_e.swSTLQuality_Fine);

                string stlOut = Path.Combine(swDir, "NACA4412_Endplate_160mm_WithTapPorts_FIXED.STL");
                doc.Extension.SaveAs(stlOut, (int)swSaveAsVersion_e.swSaveAsCurrentVersion, (int)swSaveAsOptions_e.swSaveAsOptions_Silent, null, ref e, ref w);
                sw.CloseDoc(doc.GetTitle());
                Console.WriteLine("Saved fixed Endplate STL: " + stlOut);
            }
        } finally {
            try { sw.ExitApp(); } catch {}
        }
    }
}

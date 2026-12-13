using System;
using UnityEditor;

namespace VRVideo.Editor
{
    /// <summary>
    /// Deterministic Quest-safe FBX importer settings scoped strictly to the 15 sculpted
    /// 3D hardware models shipped in Packages/com.vrvideo.player/Runtime/Prefabs/Models/*.fbx.
    /// Guarantees lightmap UV2 generation, low VRAM footprint (isReadable = false), and zero
    /// extraneous cameras, lights, or animation clips across every Unity machine.
    /// </summary>
    public class VRVideoModelImporterPostprocessor : AssetPostprocessor
    {
        private const string ModelsPrefix = "Packages/com.vrvideo.player/Runtime/Prefabs/Models/";

        private void OnPreprocessModel()
        {
            if (string.IsNullOrEmpty(assetPath))
            {
                return;
            }

            string normalized = assetPath.Replace('\\', '/');
            if (!normalized.StartsWith(ModelsPrefix, StringComparison.OrdinalIgnoreCase) ||
                !normalized.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase))
            {
                return;
            }

            ModelImporter importer = assetImporter as ModelImporter;
            if (importer == null)
            {
                return;
            }

            importer.generateSecondaryUV = true;
            importer.isReadable = false;
            importer.importCameras = false;
            importer.importLights = false;
            importer.importAnimation = false;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            importer.meshCompression = ModelImporterMeshCompression.Low;
        }
    }
}

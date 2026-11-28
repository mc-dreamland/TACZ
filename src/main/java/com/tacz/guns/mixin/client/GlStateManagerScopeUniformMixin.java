package com.tacz.guns.mixin.client;

import com.mojang.blaze3d.opengl.GlStateManager;
import com.tacz.guns.client.render.scope.ScopeDepthCopyState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(GlStateManager.class)
public abstract class GlStateManagerScopeUniformMixin {
    @Inject(method = "glLinkProgram", at = @At("RETURN"))
    private static void tacz$onProgramLinked(int program, CallbackInfo ci) {
        ScopeDepthCopyState.onProgramLinked(program);
    }

    @Inject(method = "glDeleteProgram", at = @At("RETURN"))
    private static void tacz$onProgramDeleted(int program, CallbackInfo ci) {
        ScopeDepthCopyState.onProgramDeleted(program);
    }
}

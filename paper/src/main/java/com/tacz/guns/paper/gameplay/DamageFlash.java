package com.tacz.guns.paper.gameplay;

import org.bukkit.World;
import org.bukkit.WorldBorder;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitTask;

import java.util.HashMap;
import java.util.Map;

final class DamageFlash {
    private final Plugin plugin;
    private final WorldBorder warning;
    private final Map<Player, Flash> active = new HashMap<>();

    DamageFlash(Plugin plugin) {
        this.plugin = plugin;
        warning = plugin.getServer().createWorldBorder();
        // Keep the border wall at the world limit while bringing its warning tint to the player.
        warning.setSize(warning.getMaxSize());
        warning.setWarningDistance((int) warning.getMaxSize());
    }

    void show(Player player) {
        int duration = plugin.getConfig().getInt("gameplay.damage-flash.duration-ticks", 6);
        if (duration <= 0) {
            clear(player);
            return;
        }
        WorldBorder current = player.getWorldBorder();
        Flash previous = active.get(player);
        if (previous != null) previous.expiry.cancel();
        WorldBorder original = previous != null && current == warning ? previous.original : current;
        if (current != warning) player.setWorldBorder(warning);
        BukkitTask expiry = plugin.getServer().getScheduler().runTaskLater(plugin, () -> clear(player), duration);
        active.put(player, new Flash(original, expiry));
    }

    void clear(Player player) {
        Flash flash = active.remove(player);
        if (flash != null) restore(player, flash);
    }

    void clearAll() {
        active.forEach(this::restore);
        active.clear();
    }

    private void restore(Player player, Flash flash) {
        flash.expiry.cancel();
        if (player.getWorldBorder() != warning) return;
        World originalWorld = flash.original == null ? null : flash.original.getWorld();
        player.setWorldBorder(originalWorld == null || originalWorld.equals(player.getWorld()) ? flash.original : null);
    }

    private record Flash(WorldBorder original, BukkitTask expiry) {}
}

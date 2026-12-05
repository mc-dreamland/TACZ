package com.tacz.guns.paper.gameplay;

import org.bukkit.GameMode;
import org.bukkit.NamespacedKey;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerItemConsumeEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.bukkit.persistence.PersistentDataType;

public final class GoldenHeartConsumeListener implements Listener {
    private static final NamespacedKey GAIN_KEY = new NamespacedKey("tacz", "golden_hearts_gain");
    private static final NamespacedKey CAP_KEY = new NamespacedKey("tacz", "golden_hearts_cap");
    private static final NamespacedKey CAPACITY_MODIFIER_KEY = new NamespacedKey("tacz", "golden_hearts_capacity");

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onConsume(PlayerItemConsumeEvent event) {
        ItemStack item = event.getItem();
        var data = item.getPersistentDataContainer();
        if (!data.has(GAIN_KEY, PersistentDataType.INTEGER) || !data.has(CAP_KEY, PersistentDataType.INTEGER)) return;

        int gain = data.getOrDefault(GAIN_KEY, PersistentDataType.INTEGER, 0);
        int cap = data.getOrDefault(CAP_KEY, PersistentDataType.INTEGER, 0);
        if (gain <= 0 || cap <= 0) return;

        Player player = event.getPlayer();
        PlayerInventory inventory = player.getInventory();
        ItemStack held = inventory.getItem(event.getHand());
        if (held.isEmpty() || !held.isSimilar(item)) return;
        event.setCancelled(true);
        if (player.getGameMode() != GameMode.CREATIVE) {
            ItemStack remaining = held.clone();
            remaining.setAmount(held.getAmount() - 1);
            inventory.setItem(event.getHand(), remaining.isEmpty() ? null : remaining);
        }
        grantAbsorption(player, gain, cap);
    }

    private static void grantAbsorption(Player player, double gain, double cap) {
        double current = player.getAbsorptionAmount();
        double target = Math.min(cap, current + gain);
        if (target <= current) return;

        AttributeInstance capacity = player.getAttribute(Attribute.MAX_ABSORPTION);
        if (capacity == null) return;
        AttributeModifier existing = capacity.getModifier(CAPACITY_MODIFIER_KEY);
        if (existing == null || existing.getAmount() < target) {
            capacity.removeModifier(CAPACITY_MODIFIER_KEY);
            capacity.addModifier(new AttributeModifier(CAPACITY_MODIFIER_KEY, target, AttributeModifier.Operation.ADD_NUMBER));
        }
        player.setAbsorptionAmount(target);
    }
}

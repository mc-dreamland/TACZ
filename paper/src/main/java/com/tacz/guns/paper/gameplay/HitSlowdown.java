package com.tacz.guns.paper.gameplay;

import org.bukkit.NamespacedKey;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.LivingEntity;
import org.bukkit.plugin.java.JavaPlugin;

import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.UUID;

import static com.tacz.guns.paper.gameplay.GunMath.clamp;

/**
 * CS-style tagging: a bullet hit multiplies the target's movement speed by {@code 1 - amount},
 * then recovers linearly over {@code duration-ticks}. A new hit restarts the full slowdown; hits never stack.
 * The modifier is transient, so it is never saved with the entity.
 */
final class HitSlowdown {
    private final JavaPlugin plugin;
    private final NamespacedKey key;
    private final Map<UUID, Tag> tags = new HashMap<>();

    HitSlowdown(JavaPlugin plugin) {
        this.plugin = plugin;
        key = new NamespacedKey(plugin, "hit_slowdown");
    }

    void apply(LivingEntity target) {
        double amount = clamp(plugin.getConfig().getDouble("gameplay.hit-slowdown.amount", .5), 0, 1);
        int duration = plugin.getConfig().getInt("gameplay.hit-slowdown.duration-ticks", 15);
        if (amount <= 0 || duration <= 0) return;
        AttributeInstance speed = target.getAttribute(Attribute.MOVEMENT_SPEED);
        if (speed == null) return;
        Tag tag = tags.get(target.getUniqueId());
        // Shotgun pellets land in the same tick; skip rewriting an identical, already-full modifier.
        if (tag != null && tag.target == target && tag.left == duration && tag.duration == duration && tag.amount == amount) return;
        tags.put(target.getUniqueId(), new Tag(target, amount, duration));
        set(speed, amount);
    }

    void tick() {
        for (Iterator<Tag> iterator = tags.values().iterator(); iterator.hasNext(); ) {
            Tag tag = iterator.next();
            AttributeInstance speed = tag.target.getAttribute(Attribute.MOVEMENT_SPEED);
            if (speed == null || !tag.target.isValid() || --tag.left <= 0) {
                if (speed != null) speed.removeModifier(key);
                iterator.remove();
                continue;
            }
            set(speed, tag.amount * tag.left / tag.duration);
        }
    }

    void clear() {
        for (Tag tag : tags.values()) {
            AttributeInstance speed = tag.target.getAttribute(Attribute.MOVEMENT_SPEED);
            if (speed != null) speed.removeModifier(key);
        }
        tags.clear();
    }

    private void set(AttributeInstance speed, double slowdown) {
        speed.removeModifier(key);
        speed.addTransientModifier(new AttributeModifier(key, -slowdown, AttributeModifier.Operation.MULTIPLY_SCALAR_1));
    }

    private static final class Tag {
        final LivingEntity target; final double amount; final int duration; int left;
        Tag(LivingEntity target, double amount, int duration) {
            this.target = target; this.amount = amount; this.duration = duration; left = duration;
        }
    }
}

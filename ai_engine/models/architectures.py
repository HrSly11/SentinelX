"""Three PyTorch neural architectures with explicit Spatial Attention Maps and Grad-CAM++ target layers."""

from __future__ import annotations

from typing import Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

from ai_engine.config import IN_CHANNELS, NUM_CLASSES


class SpatialChannelCBAM(nn.Module):
    """Convolutional Block Attention Module (Channel + Spatial Gate) exposing 2D attention map."""

    def __init__(self, channels: int) -> None:
        super().__init__()
        reduced = max(4, channels // 4)
        self.channel_mlp = nn.Sequential(
            nn.AdaptiveAvgPool2d(1),
            nn.Conv2d(channels, reduced, kernel_size=1),
            nn.GELU(),
            nn.Conv2d(reduced, channels, kernel_size=1),
            nn.Sigmoid(),
        )
        self.spatial_conv = nn.Sequential(
            nn.Conv2d(2, 1, kernel_size=5, padding=2, bias=False),
            nn.BatchNorm2d(1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        ch_weight = self.channel_mlp(x)
        x_ch = x * ch_weight
        avg_out = torch.mean(x_ch, dim=1, keepdim=True)
        max_out, _ = torch.max(x_ch, dim=1, keepdim=True)
        learned_gate = self.spatial_conv(torch.cat([avg_out, max_out], dim=1))
        # Combine learned gate with normalized feature energy for crisp spatial localization
        energy = torch.mean(torch.abs(x_ch), dim=1, keepdim=True)
        energy_norm = energy / (
            torch.amax(energy, dim=(2, 3), keepdim=True) + 1e-6
        )
        attn_map = 0.55 * learned_gate + 0.45 * energy_norm
        out = x_ch * (0.5 + attn_map)
        return out, attn_map


class CyberCNN_Attention(nn.Module):
    """3-block Convolutional network with CBAM Spatial-Channel Attention for 64x64 byteplots."""

    def __init__(
        self,
        num_classes: int = NUM_CLASSES,
        hidden_dim: int = 64,
        dropout: float = 0.25,
    ) -> None:
        super().__init__()
        self.conv_block1 = nn.Sequential(
            nn.Conv2d(IN_CHANNELS, 16, kernel_size=3, padding=1),
            nn.BatchNorm2d(16),
            nn.GELU(),
            nn.MaxPool2d(2),  # 32x32
        )
        self.conv_block2 = nn.Sequential(
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.GELU(),
            nn.MaxPool2d(2),  # 16x16
        )
        self.conv_block3 = nn.Sequential(
            nn.Conv2d(32, 48, kernel_size=3, padding=1),
            nn.BatchNorm2d(48),
            nn.GELU(),
        )
        self.attention_module = SpatialChannelCBAM(48)
        self.pool = nn.AdaptiveAvgPool2d((4, 4))
        self.dropout = nn.Dropout(p=dropout)
        self.fc1 = nn.Linear(48 * 4 * 4, hidden_dim)
        self.act = nn.GELU()
        self.fc2 = nn.Linear(hidden_dim, num_classes)

        self.last_attention_map: Optional[torch.Tensor] = None
        self.last_embedding: Optional[torch.Tensor] = None

    def get_target_conv_layer(self) -> nn.Module:
        """Return target convolutional block for Grad-CAM++ hooks."""
        return self.conv_block3

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h1 = self.conv_block1(x)
        h2 = self.conv_block2(h1)
        h3 = self.conv_block3(h2)
        h_att, attn_map = self.attention_module(h3)
        self.last_attention_map = attn_map
        pooled = self.pool(h_att).flatten(1)
        emb = self.act(self.fc1(self.dropout(pooled)))
        self.last_embedding = emb
        logits = self.fc2(self.dropout(emb))
        return logits


class ResidualCyberBlock(nn.Module):
    """Residual block with 1x1 projection shortcut."""

    def __init__(self, in_ch: int, out_ch: int, stride: int = 1) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(in_ch, out_ch, kernel_size=3, stride=stride, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(out_ch)
        self.conv2 = nn.Conv2d(out_ch, out_ch, kernel_size=3, stride=1, padding=1, bias=False)
        self.bn2 = nn.BatchNorm2d(out_ch)
        self.shortcut = (
            nn.Sequential(
                nn.Conv2d(in_ch, out_ch, kernel_size=1, stride=stride, bias=False),
                nn.BatchNorm2d(out_ch),
            )
            if (stride != 1 or in_ch != out_ch)
            else nn.Identity()
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = F.gelu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out = F.gelu(out + self.shortcut(x))
        return out


class ResNet_CyberLite(nn.Module):
    """Residual network with skip connections and Spatial Attention Gate for 64x64 byteplots."""

    def __init__(
        self,
        num_classes: int = NUM_CLASSES,
        hidden_dim: int = 64,
        dropout: float = 0.25,
    ) -> None:
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv2d(IN_CHANNELS, 16, kernel_size=3, stride=2, padding=1, bias=False),  # 32x32
            nn.BatchNorm2d(16),
            nn.GELU(),
        )
        self.res_block1 = ResidualCyberBlock(16, 32, stride=2)  # 16x16
        self.res_block2 = ResidualCyberBlock(32, 48, stride=1)  # 16x16
        self.spatial_gate = SpatialChannelCBAM(48)
        self.pool = nn.AdaptiveAvgPool2d((2, 2))
        self.dropout = nn.Dropout(p=dropout)
        self.fc1 = nn.Linear(48 * 2 * 2, hidden_dim)
        self.act = nn.GELU()
        self.fc2 = nn.Linear(hidden_dim, num_classes)

        self.last_attention_map: Optional[torch.Tensor] = None
        self.last_embedding: Optional[torch.Tensor] = None

    def get_target_conv_layer(self) -> nn.Module:
        """Return target residual convolutional block for Grad-CAM++ hooks."""
        return self.res_block2

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        s = self.stem(x)
        r1 = self.res_block1(s)
        r2 = self.res_block2(r1)
        r_att, attn_map = self.spatial_gate(r2)
        self.last_attention_map = attn_map
        pooled = self.pool(r_att).flatten(1)
        emb = self.act(self.fc1(self.dropout(pooled)))
        self.last_embedding = emb
        return self.fc2(self.dropout(emb))


class ViT_Hybrid_PatchAttention(nn.Module):
    """Hybrid Convolutional-Stem Vision Transformer with Multi-Head Self-Attention."""

    def __init__(
        self,
        num_classes: int = NUM_CLASSES,
        hidden_dim: int = 64,
        dropout: float = 0.25,
    ) -> None:
        super().__init__()
        embed_dim = 32
        self.conv_stem = nn.Sequential(
            nn.Conv2d(IN_CHANNELS, 24, kernel_size=3, stride=2, padding=1),  # 32x32
            nn.BatchNorm2d(24),
            nn.GELU(),
            nn.Conv2d(24, embed_dim, kernel_size=3, stride=2, padding=1),  # 16x16
            nn.BatchNorm2d(embed_dim),
            nn.GELU(),
        )
        self.token_pool = nn.AvgPool2d(kernel_size=2, stride=2)  # 8x8 = 64 tokens
        self.pos_embed = nn.Parameter(torch.randn(1, 64, embed_dim) * 0.02)
        self.norm1 = nn.LayerNorm(embed_dim)
        self.mha = nn.MultiheadAttention(
            embed_dim=embed_dim,
            num_heads=4,
            dropout=dropout,
            batch_first=True,
        )
        self.norm2 = nn.LayerNorm(embed_dim)
        self.ffn = nn.Sequential(
            nn.Linear(embed_dim, hidden_dim),
            nn.GELU(),
            nn.Dropout(p=dropout),
            nn.Linear(hidden_dim, embed_dim),
        )
        self.dropout = nn.Dropout(p=dropout)
        self.fc_embed = nn.Linear(embed_dim * 2, hidden_dim)
        self.classifier = nn.Linear(hidden_dim, num_classes)

        self.last_attention_map: Optional[torch.Tensor] = None
        self.last_embedding: Optional[torch.Tensor] = None

    def get_target_conv_layer(self) -> nn.Module:
        """Return convolutional stem layer for Grad-CAM++ hooks."""
        return self.conv_stem

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        stem_feat = self.conv_stem(x)  # (B, 32, 16, 16)
        tokens_2d = self.token_pool(stem_feat)  # (B, 32, 8, 8)
        b, c, h_t, w_t = tokens_2d.shape
        tokens = tokens_2d.flatten(2).transpose(1, 2) + self.pos_embed  # (B, 64, 32)

        normed = self.norm1(tokens)
        attn_out, attn_weights = self.mha(
            normed, normed, normed, need_weights=True, average_attn_weights=True
        )
        tokens = tokens + attn_out
        tokens = tokens + self.ffn(self.norm2(tokens))

        # Project patch self-attention weights (B, 64, 64) + token norm to 2D spatial map (B, 1, 8, 8)
        patch_importance = attn_weights.mean(dim=1).view(b, 1, h_t, w_t)
        token_energy = torch.mean(torch.abs(tokens_2d), dim=1, keepdim=True)
        token_energy = token_energy / (torch.amax(token_energy, dim=(2, 3), keepdim=True) + 1e-6)
        patch_importance = patch_importance / (
            torch.amax(patch_importance, dim=(2, 3), keepdim=True) + 1e-6
        )
        self.last_attention_map = 0.55 * patch_importance + 0.45 * token_energy

        mean_tok = tokens.mean(dim=1)
        max_tok, _ = tokens.max(dim=1)
        combined = torch.cat([mean_tok, max_tok], dim=1)
        emb = F.gelu(self.fc_embed(self.dropout(combined)))
        self.last_embedding = emb
        return self.classifier(self.dropout(emb))


# Aliases for full spec compatibility
ResNet18_CyberLite = ResNet_CyberLite
ViT_PatchAttention = ViT_Hybrid_PatchAttention


def create_model(
    model_name: str,
    num_classes: int = NUM_CLASSES,
    hidden_dim: int = 64,
    dropout: float = 0.25,
) -> nn.Module:
    """Instantiate one of the three registered PyTorch cybersecurity architectures."""
    name = model_name.strip()
    if name == "CyberCNN_Attention":
        return CyberCNN_Attention(num_classes=num_classes, hidden_dim=hidden_dim, dropout=dropout)
    if name in ("ResNet_CyberLite", "ResNet18_CyberLite"):
        return ResNet_CyberLite(num_classes=num_classes, hidden_dim=hidden_dim, dropout=dropout)
    if name in ("ViT_Hybrid_PatchAttention", "ViT_PatchAttention"):
        return ViT_Hybrid_PatchAttention(
            num_classes=num_classes, hidden_dim=hidden_dim, dropout=dropout
        )
    raise ValueError(f"Unknown model architecture: {model_name}")

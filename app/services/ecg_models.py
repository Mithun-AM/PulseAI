"""
ECG Deep Learning Models — ResUnet1D & ProtoNet1D
Segmentation encoder/decoder and prototypical network classifier.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F


# ============================================================
# DIAGNOSTIC INFO — Maps codes to human-readable names + descriptions
# ============================================================

DIAGNOSTIC_INFO = {
    '1AVB':     ('First-degree AV Block',           'Electrical signals from the top to bottom chambers are slowed down, but not blocked.'),
    'AFIB':     ('Atrial Fibrillation',              'The upper heart chambers beat irregularly and often fast. This is a common arrhythmia.'),
    'AFLT':     ('Atrial Flutter',                   'A type of fast heart rhythm where the upper chambers beat too quickly but in a regular pattern.'),
    'ALMI':     ('Anterolateral MI',                 'Signs of a heart attack affecting the front and side walls of the heart.'),
    'AMI':      ('Anterior MI',                      'Signs of a heart attack affecting the front wall of the heart.'),
    'ASMI':     ('Anteroseptal MI',                  'Signs of a heart attack affecting the front wall and the septum (divider) of the heart.'),
    'CLBBB':    ('Complete Block (LBBB)',             'A blockage in the electrical pathway to the left side of the heart.'),
    'CRBBB':    ('Complete Block (RBBB)',             'A blockage in the electrical pathway to the right side of the heart.'),
    'DIG':      ('Digitalis Effect',                 'Changes in the ECG suggesting the effect of medication like Digoxin.'),
    'EL':       ('Electrolyte Imbalance',            'Signs suggesting abnormal levels of electrolytes (like potassium or calcium) in the blood.'),
    'ILBBB':    ('Incomplete LBBB',                  'Partial blockage in the electrical pathway to the left side of the heart.'),
    'ILMI':     ('Inferolateral MI',                 'Signs of a heart attack affecting the bottom and side walls of the heart.'),
    'IMI':      ('Inferior MI',                      'Signs of a heart attack affecting the bottom wall of the heart.'),
    'INJAL':    ('Injury (Anterolateral)',            'Acute injury pattern in the front and side of the heart.'),
    'INJAS':    ('Injury (Anteroseptal)',             'Acute injury pattern in the front and septum of the heart.'),
    'IPLMI':    ('Inferoposterolateral MI',           'Heart attack signs affecting bottom, back, and side walls.'),
    'IPMI':     ('Inferoposterior MI',               'Heart attack signs affecting bottom and back walls.'),
    'IRBBB':    ('Incomplete RBBB',                  'Partial blockage in the electrical pathway to the right side of the heart.'),
    'ISCAL':    ('Ischemia (Anterolateral)',          'Reduced blood flow to the front and side of the heart.'),
    'ISCAN':    ('Ischemia (Anterior)',               'Reduced blood flow to the front wall of the heart.'),
    'ISCAS':    ('Ischemia (Anteroseptal)',           'Reduced blood flow to the front and septum of the heart.'),
    'ISCIL':    ('Ischemia (Inferolateral)',          'Reduced blood flow to the bottom and side of the heart.'),
    'ISCIN':    ('Ischemia (Inferior)',               'Reduced blood flow to the bottom wall of the heart.'),
    'ISCLA':    ('Ischemia (Lateral)',                'Reduced blood flow to the side wall of the heart.'),
    'ISC_':     ('Ischemia (General)',                'Signs of reduced blood flow to the heart muscle.'),
    'IVCD':     ('Conduction Delay',                 'General delay in the spread of electrical signals through the ventricles.'),
    'LAFB':     ('Left Anterior Fascicular Block',   'Blockage in the anterior branch of the left electrical pathway.'),
    'LAO/LAE':  ('Left Atrial Enlargement',          'Enlargement or strain of the left upper heart chamber.'),
    'LMI':      ('Lateral MI',                       'Signs of a heart attack affecting the side wall of the heart.'),
    'LNGQT':    ('Long QT Syndrome',                 'The heart takes longer than normal to recharge between beats.'),
    'LPFB':     ('Left Posterior Fascicular Block',   'Blockage in the posterior branch of the left electrical pathway.'),
    'LVH':      ('Left Ventricular Hypertrophy',     'Thickening of the heart\'s main pumping chamber wall.'),
    'NDT':      ('Non-diagnostic T-wave',            'Minor T-wave changes that are not specific to a single condition.'),
    'NORM':     ('Normal ECG',                       'No significant abnormalities detected. The heart rhythm and structure appear normal.'),
    'NST_':     ('Non-specific Changes',             'Minor ST-segment changes that are not specific to a single condition.'),
    'PACE':     ('Paced Rhythm',                     'external factors effecting the rythm of the heart beat, may be panic'),
    'PSVT':     ('Supraventricular Tachycardia',     'A fast heart rhythm starting in the upper chambers.'),
    'PVC':      ('Premature Contraction (PVC)',       'Extra heartbeats starting in the lower chambers (ventricles).'),
    'RAO/RAE':  ('Right Atrial Enlargement',         'Enlargement or strain of the right upper heart chamber.'),
    'WPW':      ('Wolff-Parkinson-White',            'An extra electrical pathway in the heart causing fast heartbeat.'),
}


# ============================================================
# MODEL BUILDING BLOCKS
# ============================================================

class SEBlock1D(nn.Module):
    """Squeeze-and-Excitation block for 1D signals."""
    def __init__(self, channel, reduction=16):
        super(SEBlock1D, self).__init__()
        self.avg_pool = nn.AdaptiveAvgPool1d(1)
        self.fc = nn.Sequential(
            nn.Linear(channel, channel // reduction, bias=False),
            nn.ReLU(inplace=True),
            nn.Linear(channel // reduction, channel, bias=False),
            nn.Sigmoid()
        )

    def forward(self, x):
        b, c, _ = x.size()
        y = self.avg_pool(x).view(b, c)
        y = self.fc(y).view(b, c, 1)
        return x * y


class ResidualBlock1D(nn.Module):
    """Residual block with SE attention for 1D convolutions."""
    def __init__(self, in_channels, out_channels, kernel_size=3, stride=1, padding=1):
        super(ResidualBlock1D, self).__init__()
        self.conv1 = nn.Conv1d(in_channels, out_channels, kernel_size, stride, padding)
        self.bn1 = nn.BatchNorm1d(out_channels)
        self.relu = nn.ReLU(inplace=True)
        self.conv2 = nn.Conv1d(out_channels, out_channels, kernel_size, 1, padding)
        self.bn2 = nn.BatchNorm1d(out_channels)
        self.se = SEBlock1D(out_channels)

        self.skip = nn.Sequential()
        if stride != 1 or in_channels != out_channels:
            self.skip = nn.Sequential(
                nn.Conv1d(in_channels, out_channels, 1, stride, 0),
                nn.BatchNorm1d(out_channels)
            )

    def forward(self, x):
        residual = self.skip(x)
        out = self.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out = self.se(out)
        out += residual
        return self.relu(out)


class AttentionGate1D(nn.Module):
    """Attention gate for skip connections in the decoder."""
    def __init__(self, F_g, F_l, F_int):
        super(AttentionGate1D, self).__init__()
        self.W_g = nn.Sequential(
            nn.Conv1d(F_g, F_int, kernel_size=1, stride=1, padding=0, bias=True),
            nn.BatchNorm1d(F_int)
        )
        self.W_x = nn.Sequential(
            nn.Conv1d(F_l, F_int, kernel_size=1, stride=1, padding=0, bias=True),
            nn.BatchNorm1d(F_int)
        )
        self.psi = nn.Sequential(
            nn.Conv1d(F_int, 1, kernel_size=1, stride=1, padding=0, bias=True),
            nn.BatchNorm1d(1),
            nn.Sigmoid()
        )
        self.relu = nn.ReLU(inplace=True)

    def forward(self, g, x):
        g1 = self.W_g(g)
        x1 = self.W_x(x)
        if g1.shape[2] != x1.shape[2]:
            g1 = F.interpolate(g1, size=x1.shape[2], mode='linear', align_corners=False)
        psi = self.relu(g1 + x1)
        psi = self.psi(psi)
        return x * psi


# ============================================================
# ResUnet1D — Segmentation Model
# ============================================================

class ResUnet1D(nn.Module):
    """Residual U-Net for 1D ECG segmentation (P/QRS/T wave detection)."""
    def __init__(self, in_channels=1, out_channels=4, filters=None):
        super(ResUnet1D, self).__init__()
        if filters is None:
            filters = [32, 64, 128, 256]
        self.filters = filters

        # Encoder
        self.input_layer = nn.Sequential(
            nn.Conv1d(in_channels, filters[0], kernel_size=3, padding=1),
            nn.BatchNorm1d(filters[0]),
            nn.ReLU(inplace=True),
            nn.Conv1d(filters[0], filters[0], kernel_size=3, padding=1),
        )
        self.input_skip = nn.Conv1d(in_channels, filters[0], kernel_size=1, padding=0)

        self.res1 = ResidualBlock1D(filters[0], filters[1], stride=2)
        self.res2 = ResidualBlock1D(filters[1], filters[2], stride=2)
        self.res3 = ResidualBlock1D(filters[2], filters[3], stride=2)

        # Bridge
        self.bridge = ResidualBlock1D(filters[3], filters[3] * 2, stride=2)

        # Decoder
        self.att3 = AttentionGate1D(F_g=filters[3] * 2, F_l=filters[3], F_int=filters[2])
        self.conv3 = ResidualBlock1D(filters[3] * 2 + filters[3], filters[3])

        self.att2 = AttentionGate1D(F_g=filters[3], F_l=filters[2], F_int=filters[1])
        self.conv2 = ResidualBlock1D(filters[3] + filters[2], filters[2])

        self.att1 = AttentionGate1D(F_g=filters[2], F_l=filters[1], F_int=filters[0])
        self.conv1 = ResidualBlock1D(filters[2] + filters[1], filters[1])

        self.att0 = AttentionGate1D(F_g=filters[1], F_l=filters[0], F_int=filters[0] // 2)
        self.conv0 = ResidualBlock1D(filters[1] + filters[0], filters[0])

        # Output
        self.final = nn.Conv1d(filters[0], out_channels, kernel_size=1)

    def forward(self, x):
        x0 = self.input_layer(x) + self.input_skip(x)
        x1 = self.res1(x0)
        x2 = self.res2(x1)
        x3 = self.res3(x2)
        b = self.bridge(x3)

        d3 = F.interpolate(b, size=x3.size(2), mode='linear', align_corners=False)
        d3 = torch.cat((self.att3(d3, x3), d3), dim=1)
        d3 = self.conv3(d3)

        d2 = F.interpolate(d3, size=x2.size(2), mode='linear', align_corners=False)
        d2 = torch.cat((self.att2(d2, x2), d2), dim=1)
        d2 = self.conv2(d2)

        d1 = F.interpolate(d2, size=x1.size(2), mode='linear', align_corners=False)
        d1 = torch.cat((self.att1(d1, x1), d1), dim=1)
        d1 = self.conv1(d1)

        d0 = F.interpolate(d1, size=x0.size(2), mode='linear', align_corners=False)
        d0 = torch.cat((self.att0(d0, x0), d0), dim=1)
        d0 = self.conv0(d0)

        return self.final(d0)

    def extract_features(self, x):
        """Extract bottleneck features for classification."""
        x0 = self.input_layer(x) + self.input_skip(x)
        x1 = self.res1(x0)
        x2 = self.res2(x1)
        x3 = self.res3(x2)
        return self.bridge(x3)


# ============================================================
# ProtoNet1D — Prototypical Network Classifier
# ============================================================

class ProtoNet1D(nn.Module):
    """Prototypical Network using ResUnet1D encoder for few-shot classification."""
    def __init__(self, encoder, embedding_dim=512):
        super(ProtoNet1D, self).__init__()
        self.encoder = encoder
        self.avg_pool = nn.AdaptiveAvgPool1d(1)

    def forward(self, x):
        features = self.encoder.extract_features(x)
        embeddings = self.avg_pool(features).squeeze(2)
        return embeddings

import React from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Typography,
  Button,
  Box,
  Alert,
  Checkbox,
  FormControlLabel,
  Paper,
  Divider,
} from '@mui/material';
import WarningIcon from '@mui/icons-material/Warning';
import LocalHospitalIcon from '@mui/icons-material/LocalHospital';
import GavelIcon from '@mui/icons-material/Gavel';

interface MedicalDisclaimerProps {
  onAccept: () => void;
}

const MedicalDisclaimer: React.FC<MedicalDisclaimerProps> = ({ onAccept }) => {
  const [acknowledged, setAcknowledged] = React.useState(false);

  return (
    <Dialog
      open={true}
      maxWidth="md"
      fullWidth
      disableEscapeKeyDown
      aria-labelledby="medical-disclaimer-title"
    >
      <DialogTitle id="medical-disclaimer-title">
        <Box display="flex" alignItems="center" gap={2}>
          <LocalHospitalIcon color="primary" fontSize="large" />
          <Typography variant="h4" component="h2">
            Horizon EchoLife Medical Disclaimer
          </Typography>
        </Box>
      </DialogTitle>
      
      <DialogContent>
        <Alert severity="warning" icon={<WarningIcon />} sx={{ mb: 3 }}>
          <Typography variant="subtitle1" fontWeight="bold" gutterBottom>
            Important Medical Notice
          </Typography>
          <Typography variant="body2">
            Horizon EchoLife may make mistakes. Please always cross-check with a certified medical professional. 
            This AI diagnosis is meant to enhance the efficiency of medical professionals, not to replace them.
          </Typography>
        </Alert>

        <Paper elevation={0} sx={{ p: 3, bgcolor: 'grey.50' }}>
          <Typography variant="h6" gutterBottom color="primary">
            Terms of Use
          </Typography>
          
          <Typography variant="body2" paragraph>
            By using Horizon EchoLife, you acknowledge and agree to the following:
          </Typography>

          <Box component="ol" sx={{ pl: 3 }}>
            <Typography component="li" variant="body2" paragraph>
              <strong>Not a Substitute for Professional Medical Advice:</strong> The information provided by 
              Horizon EchoLife is for informational purposes only and should not be used as a substitute for 
              professional medical advice, diagnosis, or treatment.
            </Typography>

            <Typography component="li" variant="body2" paragraph>
              <strong>Always Consult Healthcare Professionals:</strong> Always seek the advice of your physician 
              or other qualified healthcare provider with any questions you may have regarding a medical condition.
            </Typography>

            <Typography component="li" variant="body2" paragraph>
              <strong>AI Limitations:</strong> While our AI models are trained on extensive medical data, they 
              may make errors. All outputs must be verified by qualified medical professionals before any clinical use.
            </Typography>

            <Typography component="li" variant="body2" paragraph>
              <strong>Emergency Situations:</strong> In case of a medical emergency, call emergency services 
              immediately. Do not rely on this application for emergency medical situations.
            </Typography>

            <Typography component="li" variant="body2" paragraph>
              <strong>Data Privacy:</strong> Your health information is encrypted and handled with the highest 
              security standards. We comply with HIPAA regulations and maintain strict data privacy protocols.
            </Typography>

            <Typography component="li" variant="body2" paragraph>
              <strong>Clinical Validation Required:</strong> Any diagnostic suggestions or treatment simulations 
              must undergo proper clinical validation before implementation.
            </Typography>
          </Box>

          <Divider sx={{ my: 2 }} />

          <Typography variant="h6" gutterBottom color="primary">
            Legal Disclaimer
          </Typography>
          
          <Typography variant="body2" paragraph>
            THE INFORMATION PROVIDED BY HORIZON ECHOLIFE IS PROVIDED "AS IS" WITHOUT WARRANTY OF ANY KIND, 
            EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE IMPLIED WARRANTIES OF MERCHANTABILITY, 
            FITNESS FOR A PARTICULAR PURPOSE, OR NON-INFRINGEMENT.
          </Typography>

          <Typography variant="body2" paragraph>
            In no event shall Horizon EchoLife, its affiliates, or its licensors be liable for any direct, 
            indirect, incidental, special, consequential, or exemplary damages arising out of or in connection 
            with the use of this application.
          </Typography>
        </Paper>

        <Box sx={{ mt: 3, p: 2, bgcolor: 'info.light', borderRadius: 1 }}>
          <FormControlLabel
            control={
              <Checkbox
                checked={acknowledged}
                onChange={(e) => setAcknowledged(e.target.checked)}
                color="primary"
              />
            }
            label={
              <Typography variant="body1" color="text.primary">
                I understand and acknowledge that Horizon EchoLife is a clinical decision support tool 
                and not a replacement for professional medical judgment. I agree to all terms and conditions.
              </Typography>
            }
          />
        </Box>

        <Alert severity="info" sx={{ mt: 2 }}>
          <Typography variant="body2">
            This application is intended for use by healthcare professionals and authorized personnel only.
          </Typography>
        </Alert>
      </DialogContent>

      <DialogActions sx={{ p: 3 }}>
        <Button
          variant="contained"
          color="primary"
          onClick={onAccept}
          disabled={!acknowledged}
          size="large"
          startIcon={<GavelIcon />}
        >
          I Accept the Terms and Conditions
        </Button>
      </DialogActions>
    </Dialog>
  );
};

export default MedicalDisclaimer;
